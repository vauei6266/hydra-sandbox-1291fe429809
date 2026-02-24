"""
Structured logging for CloudWatch compatibility.
Standard keys: level, location, message, timestamp, service.
Audit extension: action, actor_id, resource_id, status for audit events.

Feedback storage (Story 5.4): linking_feedback_* actions are logged via audit_log
to CloudWatch structured log. No separate DB. Future feedback store can be added later.
"""

import logging
import os
import sys
from typing import Any, Literal, get_args

import structlog

# Audit action types per architecture
AuditAction = Literal[
    "ticket_create",
    "slack_send",
    "search",
    "nl_extraction",
    "dedup_search",  # Story 3.2: Jira dedup search
    "dedup_action",  # Story 3.2: View existing / Create anyway / Cancel
    "guided_prompt_skip",  # Story 5.3: User skipped clarification
    "guided_prompt_reply",  # Story 5.3: User provided clarification
    "linking_feedback_thumbs_up",  # Story 5.4: User thumbs up on linking
    "linking_feedback_thumbs_down",  # Story 5.4: User thumbs down on linking
    "linking_feedback_not_relevant",  # Story 5.4: User marked not relevant
    "semantic_rank",  # Story 5.5: LLM ranks discovery results
    "memory_read",  # Story 5.6: AgentCore memory read
    "memory_write",  # Story 5.6: AgentCore memory write
    "status_notify_enqueue",  # Story 5.7: Enqueue failed status notify to SQS
    "error",
]
_VALID_AUDIT_ACTIONS: frozenset[str] = frozenset(get_args(AuditAction))

# Service name for CloudWatch (env override)
SERVICE_NAME = os.getenv("SERVICE_NAME", "sidekick")


def _add_service_name(_: logging.Logger, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Add service key for CloudWatch."""
    event_dict["service"] = SERVICE_NAME
    return event_dict


def _ensure_message(_: logging.Logger, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Ensure 'message' key for CloudWatch (structlog uses 'event' by default)."""
    if "event" in event_dict:
        event_dict.setdefault("message", event_dict.pop("event"))
    return event_dict


def _add_location(_: logging.Logger, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Add location (logger name) for CloudWatch traceability."""
    event_dict["location"] = event_dict.get("logger", event_dict.get("name", ""))
    return event_dict


# Shared processors for both structlog and stdlib (foreign) entries
_shared_processors = [
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso"),
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
    _add_service_name,
    _ensure_message,
    _add_location,
]


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """
    Get a structlog logger. Call configure_logging() once before first use.
    """
    return structlog.get_logger(name)


def configure_logging(level: str | int = "DEBUG") -> None:
    """
    Initialize structured logging. Call once at app startup.
    Replaces basicConfig; produces JSON per line for CloudWatch.
    Integrates with stdlib so both structlog and logging.getLogger() output JSON.
    """
    log_level = level if isinstance(level, int) else getattr(logging, str(level).upper(), logging.DEBUG)

    structlog.configure(
        processors=_shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=_shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(log_level)


def audit_log(
    logger: structlog.stdlib.BoundLogger,
    action: AuditAction,
    *,
    actor_id: str | None = None,
    resource_id: str | None = None,
    status: str,
    message: str = "",
    **kwargs: Any,
) -> None:
    """
    Emit an audit event with action, actor_id, resource_id, status.
    Use for: ticket_create, slack_send, search, nl_extraction, error.
    """
    if action not in _VALID_AUDIT_ACTIONS:
        raise ValueError(f"Invalid audit action '{action}'. Must be one of: {sorted(_VALID_AUDIT_ACTIONS)}")
    log_method = logger.error if action == "error" else logger.info
    log_method(
        message or f"audit:{action}",
        action=action,
        actor_id=actor_id,
        resource_id=resource_id,
        status=status,
        **kwargs,
    )
