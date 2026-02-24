"""Action handlers for New Initiative dedup flow (Story 3.2, 3.3).

Handles block_actions: View existing, Create anyway, Cancel.
Story 5.3: Skip clarification (guided prompts).
All handlers ack() within 3 seconds; defer long work to async if needed.
Never leave user without a response (Architecture: error handling).
"""

import json
import threading

from slack_bolt import Ack
from slack_sdk import WebClient
from slack_sdk.models.blocks import MarkdownTextObject, SectionBlock

from config.logging import audit_log, get_logger
from flows.guided_prompts import clear_pending_state, dict_to_extracted, get_pending_state
from flows.ticket_creation import run_ticket_creation
from tools.extraction.extractor import ExtractionResult

logger = get_logger(__name__)


def _post_error_fallback(client: WebClient, channel_id: str, thread_ts: str, handler_name: str) -> None:
    """Post error message to user when handler fails. Never leave user without response."""
    if not client or not channel_id:
        return
    try:
        client.chat_postMessage(
            channel=channel_id,
            thread_ts=thread_ts or None,
            text="Sorry, something went wrong. Please try again.",
        )
    except Exception:
        logger.exception("%s: failed to post error fallback", handler_name)


def _parse_value(value: str | None) -> dict:
    """Parse JSON value from button; return empty dict on failure."""
    if not value:
        return {}
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return {}


def _build_view_link(existing_key: str, existing_url: str) -> str | None:
    """Build valid Jira browse URL. Returns None if URL cannot be constructed."""
    if existing_url and existing_url.strip():
        return existing_url.strip()
    if existing_key:
        from config.settings import JIRA_BASE_URL

        base = (JIRA_BASE_URL or "").strip().rstrip("/")
        return f"{base}/browse/{existing_key}" if base else None
    return None


def handle_dedup_view_existing(ack: Ack, body: dict, client: WebClient):
    """View existing: reply in thread with ticket link (Block Kit). End flow."""
    ack()
    actor_id = body.get("user", {}).get("id", "")
    channel_id = body.get("channel", {}).get("id", "")
    message_ts = body.get("message", {}).get("ts", "")
    actions = body.get("actions", [])

    if not actions:
        _post_error_fallback(client, channel_id, message_ts, "handle_dedup_view_existing")
        return

    try:
        value = _parse_value(actions[0].get("value"))
        existing_key = value.get("existing_key", "")
        existing_url = value.get("existing_url", "")

        link = _build_view_link(existing_key, existing_url)

        audit_log(
            logger,
            "dedup_action",
            actor_id=actor_id,
            status="completed",
            message="User chose View existing",
            existing_key=existing_key,
        )

        if link:
            # Block Kit: section with descriptive link per UX spec
            section = SectionBlock(
                text=MarkdownTextObject(text=f"<{link}|View {existing_key}>"),
            )
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=message_ts,
                blocks=[section.to_dict()],
                text=link,
            )
        else:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=message_ts,
                text=f"Ticket key: {existing_key} (configure JIRA_BASE_URL for link)",
            )
    except Exception:
        logger.exception("dedup_view_existing handler failed")
        _post_error_fallback(client, channel_id, message_ts, "handle_dedup_view_existing")


def handle_dedup_create_anyway(ack: Ack, body: dict, client: WebClient):
    """Create anyway: run ticket creation in background thread; ack immediately."""
    ack()
    actor_id = body.get("user", {}).get("id", "")
    channel_id = body.get("channel", {}).get("id", "")
    message_ts = body.get("message", {}).get("ts", "")
    actions = body.get("actions", [])

    if not actions:
        _post_error_fallback(client, channel_id, message_ts, "handle_dedup_create_anyway")
        return

    ctx_channel = channel_id
    ctx_thread = message_ts
    try:
        value = _parse_value(actions[0].get("value"))
        ctx_channel = value.get("channel_id") or channel_id
        ctx_thread = value.get("thread_ts") or message_ts
        description = value.get("description", "")
        existing_key = value.get("existing_key", "")

        audit_log(
            logger,
            "dedup_action",
            actor_id=actor_id,
            status="completed",
            message="User chose Create anyway",
            description=description[:50],
        )

        dedup_results = [{"key": existing_key}] if existing_key else None

        def _run():
            run_ticket_creation(
                description=description,
                user_id=actor_id,
                channel_id=ctx_channel,
                thread_ts=ctx_thread,
                client=client,
                dedup_results=dedup_results,
            )

        t = threading.Thread(target=_run, daemon=True)
        t.start()
    except Exception:
        logger.exception("dedup_create_anyway handler failed")
        _post_error_fallback(client, ctx_channel, ctx_thread, "handle_dedup_create_anyway")


def handle_dedup_cancel(ack: Ack, body: dict, client: WebClient):
    """Cancel: post 'Cancelled.' in thread. End flow."""
    ack()
    actor_id = body.get("user", {}).get("id", "")
    channel_id = body.get("channel", {}).get("id", "")
    message_ts = body.get("message", {}).get("ts", "")
    actions = body.get("actions", [])

    if not actions:
        _post_error_fallback(client, channel_id, message_ts, "handle_dedup_cancel")
        return

    ctx_channel = channel_id
    ctx_thread = message_ts
    try:
        value = _parse_value(actions[0].get("value"))
        ctx_channel = value.get("channel_id") or channel_id
        ctx_thread = value.get("thread_ts") or message_ts

        audit_log(
            logger,
            "dedup_action",
            actor_id=actor_id,
            status="completed",
            message="User chose Cancel",
        )
        client.chat_postMessage(
            channel=ctx_channel,
            thread_ts=ctx_thread,
            text="Cancelled.",
        )
    except Exception:
        logger.exception("dedup_cancel handler failed")
        _post_error_fallback(client, ctx_channel, ctx_thread, "handle_dedup_cancel")


def handle_skip_clarification(ack: Ack, body: dict, client: WebClient):
    """Skip guided prompt: proceed with current extraction (Story 5.3).

    Uses pending state (keyed by channel_id, thread_ts) instead of button value
    to avoid JSON truncation. thread_ts from message.thread_ts for thread replies.
    """
    ack()
    actor_id = body.get("user", {}).get("id", "")
    channel_id = body.get("channel", {}).get("id", "")
    message = body.get("message", {})
    # Use thread_ts for thread replies; message.ts is the prompt message's own ts
    thread_ts = message.get("thread_ts") or message.get("ts", "")

    if not channel_id or not thread_ts:
        _post_error_fallback(client, channel_id, thread_ts, "handle_skip_clarification")
        return

    state = get_pending_state(channel_id, thread_ts, actor_id)
    if not state:
        logger.warning("Skip clicked but no pending state", channel_id=channel_id, thread_ts=thread_ts)
        _post_error_fallback(client, channel_id, thread_ts, "handle_skip_clarification")
        return

    try:
        clear_pending_state(channel_id, thread_ts, actor_id)

        audit_log(
            logger,
            "guided_prompt_skip",
            actor_id=actor_id,
            status="completed",
            message="User skipped clarification",
        )

        extracted = dict_to_extracted(state.extracted)
        extraction_result = ExtractionResult(extracted=extracted, missing_fields=[])

        def _run():
            run_ticket_creation(
                description=state.description,
                user_id=state.user_id,
                channel_id=state.channel_id,
                thread_ts=state.thread_ts,
                client=client,
                dedup_results=state.dedup_results,
                extraction_result=extraction_result,
            )

        t = threading.Thread(target=_run, daemon=True)
        t.start()
    except Exception:
        logger.exception("skip_clarification handler failed")
        _post_error_fallback(client, channel_id, thread_ts, "handle_skip_clarification")
