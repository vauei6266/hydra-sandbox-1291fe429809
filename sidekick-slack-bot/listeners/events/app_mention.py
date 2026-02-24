"""Handle app_mention events — trigger discovery when user @mentions bot with a query."""

import re

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.discovery import run_discovery_async

logger = get_logger(__name__)


def _strip_bot_mention(text: str, bot_user_id: str | None = None) -> str:
    """Remove bot mention from text. E.g. '<@U123> search query' -> 'search query'."""
    if not text or not isinstance(text, str):
        return ""
    # Strip <@USER_ID> pattern(s)
    stripped = re.sub(r"<@[A-Z0-9]+>\s*", "", text.strip())
    return stripped.strip()


def app_mention_callback(event: dict, say, client: WebClient, logger_inst=None):
    """Handle app_mention: run discovery when query present, else ask how to help."""
    log = logger_inst or logger
    if not event or not isinstance(event, dict):
        log.warning("app_mention received invalid event")
        try:
            say(text="How can I help? Try @mention me with a search question or use /discover.")
        except Exception:
            log.exception("Failed to post fallback")
        return

    user_id = event.get("user") or "unknown"
    channel_id = event.get("channel") or ""
    thread_ts = event.get("thread_ts") or event.get("ts")
    text = event.get("text") or ""

    query = _strip_bot_mention(text)
    if not query:
        try:
            say(
                text="How can I help? Try @mention me with a search question or use /discover.",
                thread_ts=thread_ts,
            )
        except Exception:
            log.exception("Failed to post how-to-help")
        return

    try:
        audit_log(log, "search", actor_id=user_id, status="started", message="Discovery via app_mention", query=query)
        say(text="Searching…", thread_ts=thread_ts)
        run_discovery_async(
            query=query,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            client=client,
        )
    except Exception:
        log.exception("app_mention discovery failed")
        try:
            say(text="Search failed — please try again.", thread_ts=thread_ts)
        except Exception:
            log.exception("Failed to post error fallback")
