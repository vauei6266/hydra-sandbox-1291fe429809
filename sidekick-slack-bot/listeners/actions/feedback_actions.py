"""Action handlers for linking feedback (Story 5.4).

Handles block_actions: thumbs up, thumbs down, not relevant on auto-linked initiatives.
Fire-and-forget: ack() immediately, audit_log, no response to user.
"""

import re

from slack_bolt import Ack

from config.logging import AuditAction, audit_log, get_logger

logger = get_logger(__name__)

# Pattern for action_id: linking_feedback_{initiative_key}_{value}
ACTION_ID_PATTERN = re.compile(r"^linking_feedback_(.+)_(thumbs_up|thumbs_down|not_relevant)$")

# Map action_id value suffix to AuditAction
VALUE_TO_ACTION: dict[str, AuditAction] = {
    "thumbs_up": "linking_feedback_thumbs_up",
    "thumbs_down": "linking_feedback_thumbs_down",
    "not_relevant": "linking_feedback_not_relevant",
}


def _parse_action_id(action_id: str) -> tuple[str, str] | None:
    """Parse action_id into (initiative_key, value). Returns None if invalid."""
    if not action_id:
        return None
    m = ACTION_ID_PATTERN.match(action_id)
    if not m:
        return None
    key_part, value = m.groups()
    # Restore hyphen in key (we sanitized - to _ for action_id)
    initiative_key = key_part.replace("_", "-")
    return initiative_key, value


def handle_linking_feedback(ack: Ack, body: dict, client=None):
    """Handle linking feedback: thumbs up, thumbs down, not relevant.

    ack() immediately (fire-and-forget). Log to audit. No response to user.
    """
    ack()

    actor_id = body.get("user", {}).get("id", "")
    actions = body.get("actions", [])

    if not actions:
        logger.warning("linking_feedback: no actions in body")
        return

    action = actions[0]
    action_id = action.get("action_id", "")

    parsed = _parse_action_id(action_id)
    if not parsed:
        logger.warning("linking_feedback: could not parse action_id", action_id=action_id)
        return

    initiative_key, value = parsed

    audit_action = VALUE_TO_ACTION.get(value)
    if not audit_action:
        logger.warning("linking_feedback: unknown value", value=value)
        return

    try:
        audit_log(
            logger,
            audit_action,
            actor_id=actor_id,
            resource_id=initiative_key,
            status=value,
            message=f"User feedback on linking: {value}",
        )
    except Exception:
        logger.exception("linking_feedback: audit_log failed")
