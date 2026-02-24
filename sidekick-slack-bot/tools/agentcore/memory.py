"""AgentCore Memory wrapper for session/thread state (Story 5.6).

Session state stored via AgentCore Memory API. Namespace: actor_id (Slack user_id),
session_id (thread_ts or channel_id_thread_ts for uniqueness).

AgentCore limits (document per architecture):
- Session length: event_expiry_days (default 90) per memory resource
- Namespace size: No explicit limit; events stored per actor_id + session_id
- Fallback: When AGENTCORE_MEMORY_ID unset or API fails, use in-memory dict
  (SESSION_CACHE_ENABLED for local dev without AgentCore).
"""

import json
import os
from typing import Any

from config.logging import audit_log, get_logger
from config.settings import AGENTCORE_MEMORY_ID, AWS_REGION

logger = get_logger(__name__)

_STATE_PREFIX = "__STATE__"
_CLEARED_SENTINEL: dict[str, Any] = {"__cleared__": True}
_in_memory_fallback: dict[tuple[str, str], dict[str, Any]] = {}


def _use_agentcore() -> bool:
    """Return True if AgentCore memory should be used (memory_id set and not forcing fallback)."""
    memory_id = AGENTCORE_MEMORY_ID or os.getenv("AGENTCORE_MEMORY_ID", "")
    session_cache = os.getenv("SESSION_CACHE_ENABLED", "").lower() in ("1", "true", "yes")
    return bool(memory_id.strip()) and not session_cache


def _get_session_id(channel_id: str, thread_ts: str) -> str:
    """Build session_id for uniqueness: thread_ts or channel_id_thread_ts."""
    if not thread_ts:
        return channel_id or "default"
    return f"{channel_id}_{thread_ts}" if channel_id else thread_ts


def put_session_memory(
    actor_id: str,
    session_id: str,
    value: dict[str, Any],
    *,
    channel_id: str = "",
    thread_ts: str = "",
) -> None:
    """Store session state. Uses AgentCore when configured; otherwise in-memory fallback."""
    sid = session_id or _get_session_id(channel_id, thread_ts)
    audit_log(
        logger,
        "memory_write",
        actor_id=actor_id,
        resource_id=sid,
        status="started",
        message="Writing session state",
    )
    try:
        if _use_agentcore():
            _put_agentcore(actor_id, sid, value)
            audit_log(
                logger,
                "memory_write",
                actor_id=actor_id,
                resource_id=sid,
                status="completed",
                message="Session state written to AgentCore",
            )
        else:
            _in_memory_fallback[(actor_id, sid)] = value
            audit_log(
                logger,
                "memory_write",
                actor_id=actor_id,
                resource_id=sid,
                status="completed",
                message="Session state written to in-memory fallback",
            )
    except Exception as e:
        logger.exception("AgentCore memory write failed; using fallback")
        audit_log(
            logger,
            "memory_write",
            actor_id=actor_id,
            resource_id=sid,
            status="failed",
            message=str(e),
        )
        _in_memory_fallback[(actor_id, sid)] = value


def get_session_memory(
    actor_id: str,
    session_id: str,
    *,
    channel_id: str = "",
    thread_ts: str = "",
) -> dict[str, Any] | None:
    """Retrieve session state. Uses AgentCore when configured; otherwise in-memory fallback."""
    sid = session_id or _get_session_id(channel_id, thread_ts)
    audit_log(
        logger,
        "memory_read",
        actor_id=actor_id,
        resource_id=sid,
        status="started",
        message="Reading session state",
    )
    try:
        if _use_agentcore():
            value = _get_agentcore(actor_id, sid)
            audit_log(
                logger,
                "memory_read",
                actor_id=actor_id,
                resource_id=sid,
                status="completed",
                message="Session state read from AgentCore",
            )
            return None if value and value.get("__cleared__") else value
        value = _in_memory_fallback.get((actor_id, sid))
        audit_log(
            logger,
            "memory_read",
            actor_id=actor_id,
            resource_id=sid,
            status="completed",
            message="Session state read from in-memory fallback",
        )
        return None if value and value.get("__cleared__") else value
    except Exception as e:
        logger.exception("AgentCore memory read failed; trying fallback")
        audit_log(
            logger,
            "memory_read",
            actor_id=actor_id,
            resource_id=sid,
            status="failed",
            message=str(e),
        )
        fallback_val = _in_memory_fallback.get((actor_id, sid))
        return None if fallback_val and fallback_val.get("__cleared__") else fallback_val


def clear_session_memory(
    actor_id: str,
    session_id: str,
    *,
    channel_id: str = "",
    thread_ts: str = "",
) -> None:
    """Clear session state. For AgentCore: writes cleared sentinel so next get returns None."""
    sid = session_id or _get_session_id(channel_id, thread_ts)
    key = (actor_id, sid)
    if key in _in_memory_fallback:
        del _in_memory_fallback[key]
    if _use_agentcore():
        try:
            _put_agentcore(actor_id, sid, _CLEARED_SENTINEL)
        except Exception:
            logger.exception("AgentCore clear (sentinel write) failed")


def _put_agentcore(actor_id: str, session_id: str, value: dict[str, Any]) -> None:
    """Store state via AgentCore Memory API."""
    from bedrock_agentcore.memory.constants import ConversationalMessage, MessageRole
    from bedrock_agentcore.memory.session import MemorySessionManager

    memory_id = AGENTCORE_MEMORY_ID or os.getenv("AGENTCORE_MEMORY_ID", "")
    region = AWS_REGION or os.getenv("AWS_REGION", "us-east-1")
    manager = MemorySessionManager(memory_id=memory_id, region_name=region)
    content = _STATE_PREFIX + json.dumps(value)
    manager.add_turns(
        actor_id=actor_id,
        session_id=session_id,
        messages=[ConversationalMessage(content, MessageRole.USER)],
    )


def _get_agentcore(actor_id: str, session_id: str) -> dict[str, Any] | None:
    """Retrieve latest state from AgentCore Memory API."""
    from bedrock_agentcore.memory.session import MemorySessionManager

    memory_id = AGENTCORE_MEMORY_ID or os.getenv("AGENTCORE_MEMORY_ID", "")
    region = AWS_REGION or os.getenv("AWS_REGION", "us-east-1")
    manager = MemorySessionManager(memory_id=memory_id, region_name=region)
    events = manager.list_events(
        actor_id=actor_id,
        session_id=session_id,
        max_results=50,
        include_payload=True,
    )
    # Find most recent event with __STATE__ in payload
    # Event has "payload" key = list of {"conversational": {"content": {"text": "..."}, "role": "USER"}}
    for event in reversed(events):
        payload_list = event.get("payload", []) if hasattr(event, "get") else []
        if not isinstance(payload_list, list):
            continue
        for item in payload_list:
            if not isinstance(item, dict):
                continue
            conv = item.get("conversational", {})
            if not isinstance(conv, dict):
                continue
            content = conv.get("content", {})
            text = (content.get("text") or "") if isinstance(content, dict) else ""
            if isinstance(text, str) and text.startswith(_STATE_PREFIX):
                try:
                    return json.loads(text[len(_STATE_PREFIX) :])
                except json.JSONDecodeError:
                    continue
    return None
