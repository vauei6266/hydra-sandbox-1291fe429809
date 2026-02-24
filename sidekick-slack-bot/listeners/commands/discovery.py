from slack_bolt import Ack, Respond
from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.discovery import run_discovery_async

logger = get_logger(__name__)


def discover_command_callback(command: dict, ack: Ack, respond: Respond, client: WebClient):
    """Handle /discover slash command — ack, post 'Searching…' in thread, run discovery."""
    try:
        ack()
        query = command.get("text", "").strip()
        if not query:
            respond("Please provide a search query. Usage: `/discover <your question>`")
            return

        user_id = command["user_id"]
        channel_id = command["channel_id"]

        audit_log(logger, "search", actor_id=user_id, status="started", message="Discovery via /discover", query=query)

        resp = client.chat_postMessage(channel=channel_id, text="Searching…")
        thread_ts = resp["ts"]

        run_discovery_async(query=query, user_id=user_id, channel_id=channel_id, thread_ts=thread_ts, client=client)
    except Exception:
        logger.exception("/discover command handler failed")
        try:
            respond("Sorry, something went wrong. Please try again.")
        except Exception:
            logger.exception("Fallback respond also failed")
