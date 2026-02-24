from slack_bolt import Ack
from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.discovery import run_discovery_async

logger = get_logger(__name__)


def discover_view_callback(view: dict, ack: Ack, body: dict, client: WebClient):
    """Handle the Discover modal submission — post 'Searching…' and start discovery."""
    try:
        ack()
        user_id = body["user"]["id"]
        values = view["state"]["values"]

        query = values["query_block"]["query_input"]["value"]
        audit_log(logger, "search", actor_id=user_id, status="started", message="Discovery modal submitted", query=query)

        channel_select = values.get("channel_block", {}).get("channel_select", {})
        channel_id = channel_select.get("selected_conversation")

        if not channel_id:
            dm = client.conversations_open(users=[user_id])
            channel_id = dm["channel"]["id"]

        resp = client.chat_postMessage(channel=channel_id, text="Searching…")
        thread_ts = resp["ts"]

        run_discovery_async(query=query, user_id=user_id, channel_id=channel_id, thread_ts=thread_ts, client=client)
    except Exception:
        logger.exception("discover_view handler failed")
        try:
            fallback_channel = body.get("user", {}).get("id")
            if fallback_channel:
                dm = client.conversations_open(users=[fallback_channel])
                client.chat_postMessage(channel=dm["channel"]["id"], text="Sorry, something went wrong. Please try again.")
        except Exception:
            logger.exception("Fallback notification also failed")
