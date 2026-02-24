"""New Initiative flow orchestration. Story 3.1: entry + capture; 3.2: dedup; 3.3: ticket creation."""

import threading

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.blocks.dedup_warning import build_dedup_warning_blocks
from flows.dedup import get_strong_match
from flows.ticket_creation import run_ticket_creation
from tools.jira.client import JiraClient

logger = get_logger(__name__)


def run_new_initiative(
    description: str,
    user_id: str,
    channel_id: str,
    thread_ts: str | None,
    client: WebClient | None = None,
) -> None:
    """Orchestrate New Initiative flow. Story 3.1: posts ack; 3.2: dedup search + warning; 3.3: ticket creation."""
    try:
        if not client or not channel_id:
            audit_log(
                logger,
                "dedup_search",
                actor_id=user_id,
                status="skipped",
                message="No client or channel",
            )
            return

        # Dedup search: Jira similar initiatives
        jira = JiraClient()
        results = jira.search_initiatives(description, actor_id=user_id)
        strong_match = get_strong_match(description, results)

        if strong_match:
            audit_log(
                logger,
                "dedup_search",
                actor_id=user_id,
                status="completed",
                message="Strong match found; posting dedup warning",
                existing_key=strong_match.get("key"),
            )
            blocks, fallback = build_dedup_warning_blocks(
                existing_key=strong_match.get("key", ""),
                existing_url=strong_match.get("url", ""),
                summary=strong_match.get("summary", ""),
                channel_id=channel_id,
                thread_ts=thread_ts or "",
                description=description,
                user_id=user_id,
            )
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                blocks=blocks,
                text=fallback,
            )
        else:
            audit_log(
                logger,
                "dedup_search",
                actor_id=user_id,
                status="completed",
                message="No strong match; proceeding to create",
            )
            run_ticket_creation(
                description=description,
                user_id=user_id,
                channel_id=channel_id,
                thread_ts=thread_ts,
                client=client,
                dedup_results=results,
            )
    except Exception:
        logger.exception("New Initiative flow failed")
        audit_log(
            logger,
            "dedup_search",
            actor_id=user_id,
            status="failed",
            message="New Initiative flow error",
            description=description[:100] if description else "",
        )
        try:
            if client and channel_id:
                client.chat_postMessage(
                    channel=channel_id,
                    thread_ts=thread_ts,
                    text="Sorry, something went wrong. Please try again.",
                )
        except Exception:
            logger.exception("Failed to post error fallback")


def run_new_initiative_async(
    description: str,
    user_id: str,
    channel_id: str,
    thread_ts: str | None,
    client: WebClient | None = None,
) -> threading.Thread:
    """Run New Initiative flow in a background thread. Returns the thread for test joins."""
    t = threading.Thread(
        target=run_new_initiative,
        kwargs=dict(
            description=description,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            client=client,
        ),
        daemon=True,
    )
    t.start()
    return t
