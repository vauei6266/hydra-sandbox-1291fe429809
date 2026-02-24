"""Message handler for initiative clarification replies (Story 5.3).

When user replies in a New Initiative thread with pending guided-prompt state,
process the reply: merge into extraction and proceed to ticket creation.
"""

import threading

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.guided_prompts import (
    clear_pending_state,
    get_pending_state,
    merge_clarification_into_extracted,
)
from flows.ticket_creation import run_ticket_creation
from tools.extraction.extractor import ExtractionResult

logger = get_logger(__name__)


def _is_initiative_clarification_reply(message: dict, context: dict) -> bool:
    """Matcher: True only when we have pending clarification for this thread."""
    if message.get("bot_id"):
        return False
    channel_id = message.get("channel") or context.get("channel_id")
    thread_ts = message.get("thread_ts")
    user_id = message.get("user", "")
    if not channel_id or not thread_ts:
        return False
    return get_pending_state(channel_id, thread_ts, user_id) is not None


def handle_initiative_clarification_reply(message: dict, say, context: dict, client: WebClient):
    """Process user reply in clarification thread: merge value and proceed to create."""
    channel_id = message.get("channel") or context.get("channel_id")
    thread_ts = message.get("thread_ts")
    user_id = message.get("user", "")
    text = (message.get("text") or "").strip()

    state = get_pending_state(channel_id or "", thread_ts or "", user_id)
    if not state:
        return

    # Only the user who started the flow can provide clarification
    if user_id != state.user_id:
        try:
            client.chat_postMessage(
                channel=state.channel_id,
                thread_ts=state.thread_ts,
                text="Only the person who started this initiative can provide clarification.",
            )
        except Exception:
            logger.exception("Failed to post user verification message")
        return

    # Skip: user typed "skip" (case-insensitive)
    if text.lower() == "skip":
        _handle_skip(client, state, user_id)
        return

    # Merge clarification into extracted and proceed
    merged = merge_clarification_into_extracted(state.extracted, state.field_to_clarify, text)
    clear_pending_state(channel_id or "", thread_ts or "", user_id)

    audit_log(
        logger,
        "guided_prompt_reply",
        actor_id=user_id,
        status="completed",
        message="User provided clarification",
        field=state.field_to_clarify,
    )

    extraction_result = ExtractionResult(extracted=merged, missing_fields=[])

    def _run():
        run_ticket_creation(
            description=state.description,
            user_id=user_id,
            channel_id=state.channel_id,
            thread_ts=state.thread_ts,
            client=client,
            dedup_results=state.dedup_results,
            extraction_result=extraction_result,
        )

    t = threading.Thread(target=_run, daemon=True)
    t.start()


def _handle_skip(client: WebClient, state, user_id: str) -> None:
    """Handle skip: proceed with current extraction (field stays empty)."""
    from flows.guided_prompts import dict_to_extracted

    clear_pending_state(state.channel_id, state.thread_ts, user_id)
    extracted = dict_to_extracted(state.extracted)
    extraction_result = ExtractionResult(extracted=extracted, missing_fields=[])

    audit_log(
        logger,
        "guided_prompt_skip",
        actor_id=user_id,
        status="completed",
        message="User skipped clarification",
        field=state.field_to_clarify,
    )

    def _run():
        run_ticket_creation(
            description=state.description,
            user_id=user_id,
            channel_id=state.channel_id,
            thread_ts=state.thread_ts,
            client=client,
            dedup_results=state.dedup_results,
            extraction_result=extraction_result,
        )

    t = threading.Thread(target=_run, daemon=True)
    t.start()
