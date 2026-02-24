"""Guided prompts orchestration (Story 5.3).

When extraction returns missing/low-confidence fields, post conversational
prompts in thread. State stored via AgentCore memory (Story 5.6); fallback
to in-memory when AgentCore unavailable. TTL: 30 minutes; stale entries evicted on get.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

from slack_sdk import WebClient

from config.logging import get_logger
from flows.blocks.guided_prompt import build_guided_prompt_blocks
from tools.agentcore.memory import clear_session_memory, get_session_memory, put_session_memory
from tools.extraction.extractor import ExtractedInitiative, GUIDEABLE_FIELDS

# TTL for pending state (seconds); stale entries evicted on get
PENDING_STATE_TTL_SECONDS = 30 * 60  # 30 minutes

# Field → human-friendly question mapping (conversational, minimal)
FIELD_TO_QUESTION: dict[str, str] = {
    "cross_team_impact": "Is this single team or multi-team?",
    "tool_project_type": "What type of tool or project is this?",
    "owning_team": "Which team will own this?",
}


@dataclass
class PendingClarificationState:
    """State for a clarification in progress."""

    description: str
    extracted: dict[str, Any]  # ExtractedInitiative as dict for JSON serialization
    missing_fields: list[str]
    field_to_clarify: str
    channel_id: str
    thread_ts: str
    user_id: str
    dedup_results: list[dict] | None = None
    created_at: float = field(default_factory=time.time)


def _extracted_to_dict(extracted: ExtractedInitiative) -> dict[str, Any]:
    """Convert ExtractedInitiative to JSON-serializable dict."""
    return {
        "summary": extracted.summary,
        "problem_statement": extracted.problem_statement,
        "description": extracted.description,
        "tech_stack": extracted.tech_stack or [],
        "cross_team_impact": extracted.cross_team_impact,
        "tool_project_type": extracted.tool_project_type,
        "owning_team": extracted.owning_team,
    }


def dict_to_extracted(d: dict[str, Any]) -> ExtractedInitiative:
    """Convert dict back to ExtractedInitiative."""
    return ExtractedInitiative(
        summary=d.get("summary"),
        problem_statement=d.get("problem_statement"),
        description=d.get("description"),
        tech_stack=d.get("tech_stack") or [],
        cross_team_impact=d.get("cross_team_impact"),
        tool_project_type=d.get("tool_project_type"),
        owning_team=d.get("owning_team"),
    )


def merge_clarification_into_extracted(extracted_dict: dict[str, Any], field_name: str, value: str) -> ExtractedInitiative:
    """Merge user clarification into extracted dict, return updated ExtractedInitiative."""
    updated = dict(extracted_dict)
    if field_name in ("cross_team_impact", "tool_project_type", "owning_team"):
        updated[field_name] = value.strip() if value else None
    return dict_to_extracted(updated)


def _state_to_dict(state: PendingClarificationState) -> dict[str, Any]:
    """Serialize PendingClarificationState for memory storage."""
    return {
        "description": state.description,
        "extracted": state.extracted,
        "missing_fields": state.missing_fields,
        "field_to_clarify": state.field_to_clarify,
        "channel_id": state.channel_id,
        "thread_ts": state.thread_ts,
        "user_id": state.user_id,
        "dedup_results": state.dedup_results,
        "created_at": state.created_at,
    }


def _dict_to_state(d: dict[str, Any]) -> PendingClarificationState:
    """Deserialize dict from memory to PendingClarificationState."""
    return PendingClarificationState(
        description=d.get("description", ""),
        extracted=d.get("extracted", {}),
        missing_fields=d.get("missing_fields", []),
        field_to_clarify=d.get("field_to_clarify", ""),
        channel_id=d.get("channel_id", ""),
        thread_ts=d.get("thread_ts", ""),
        user_id=d.get("user_id", ""),
        dedup_results=d.get("dedup_results"),
        created_at=d.get("created_at", time.time()),
    )


def get_pending_state(channel_id: str, thread_ts: str, user_id: str = "") -> PendingClarificationState | None:
    """Get pending clarification state for a thread. Evicts stale entries (TTL)."""
    if not user_id or not user_id.strip():
        get_logger(__name__).warning(
            "get_pending_state called with empty user_id; using 'unknown' may cause cross-user state"
        )
    session_id = f"{channel_id}_{thread_ts}" if channel_id else thread_ts
    raw = get_session_memory(
        actor_id=user_id or "unknown",
        session_id=session_id,
        channel_id=channel_id,
        thread_ts=thread_ts,
    )
    if not raw:
        return None
    state = _dict_to_state(raw)
    if (time.time() - state.created_at) > PENDING_STATE_TTL_SECONDS:
        clear_pending_state(channel_id, thread_ts, user_id)
        return None
    return state


def clear_pending_state(channel_id: str, thread_ts: str, user_id: str = "") -> None:
    """Clear pending state after completion."""
    if not user_id or not user_id.strip():
        get_logger(__name__).warning(
            "clear_pending_state called with empty user_id; using 'unknown' may cause cross-user state"
        )
    clear_session_memory(
        actor_id=user_id or "unknown",
        session_id="",
        channel_id=channel_id,
        thread_ts=thread_ts,
    )


def post_guided_prompt(
    client: WebClient,
    channel_id: str,
    thread_ts: str,
    user_id: str,
    description: str,
    extracted: ExtractedInitiative,
    missing_fields: list[str],
    *,
    dedup_results: list[dict] | None = None,
) -> bool:
    """Post guided prompt for first missing field. Store state. Returns True if posted."""
    if not missing_fields or not channel_id or not thread_ts:
        return False

    # Filter to guideable fields only
    guideable_missing = [f for f in missing_fields if f in GUIDEABLE_FIELDS]
    if not guideable_missing:
        return False

    field_to_clarify = guideable_missing[0]
    question = FIELD_TO_QUESTION.get(field_to_clarify, f"Please provide: {field_to_clarify}")

    state = PendingClarificationState(
        description=description,
        extracted=_extracted_to_dict(extracted),
        missing_fields=guideable_missing,
        field_to_clarify=field_to_clarify,
        channel_id=channel_id,
        thread_ts=thread_ts,
        user_id=user_id,
        dedup_results=dedup_results,
    )
    session_id = f"{channel_id}_{thread_ts}" if channel_id else thread_ts
    put_session_memory(
        actor_id=user_id,
        session_id=session_id,
        value=_state_to_dict(state),
        channel_id=channel_id,
        thread_ts=thread_ts,
    )

    # Minimal context for Skip button (handler uses get_pending_state; avoids JSON truncation)
    context_value = json.dumps({"channel_id": channel_id, "thread_ts": thread_ts})

    blocks, fallback = build_guided_prompt_blocks(
        question=question,
        field_name=field_to_clarify,
        channel_id=channel_id,
        thread_ts=thread_ts,
        description=description,
        user_id=user_id,
        context_value=context_value,
    )
    client.chat_postMessage(
        channel=channel_id,
        thread_ts=thread_ts,
        blocks=blocks,
        text=fallback,
    )
    return True
