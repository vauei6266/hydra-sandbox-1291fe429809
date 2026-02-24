from slack_bolt import Ack
from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.new_initiative import run_new_initiative_async

logger = get_logger(__name__)


def new_initiative_view_callback(view: dict, ack: Ack, body: dict, client: WebClient):
    """Handle the New Initiative modal submission — post 'Analyzing…' and start flow."""
    try:
        user_id = body.get("user", {}).get("id", "")
        values = view.get("state", {}).get("values", {})

        description = (values.get("description_block", {}).get("description_input", {}).get("value", "") or "").strip()

        if not description:
            ack(response_action="errors", errors={"description_block": "Please provide a description."})
            return

        ack()
        audit_log(
            logger,
            "nl_extraction",
            actor_id=user_id,
            status="started",
            message="New Initiative modal submitted",
            description=description[:100] if description else "",
        )

        channel_select = values.get("channel_block", {}).get("channel_select", {})
        channel_id = channel_select.get("selected_conversation")

        if not channel_id:
            dm = client.conversations_open(users=[user_id])
            channel_id = dm["channel"]["id"]

        resp = client.chat_postMessage(
            channel=channel_id,
            text="Analyzing… Checking for similar initiatives…",
        )
        thread_ts = resp["ts"]

        run_new_initiative_async(
            description=description,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            client=client,
        )
    except Exception:
        logger.exception("new_initiative_view handler failed")
        try:
            fallback_user_id = body.get("user", {}).get("id")
            if fallback_user_id:
                dm = client.conversations_open(users=[fallback_user_id])
                client.chat_postMessage(
                    channel=dm["channel"]["id"],
                    text="Sorry, something went wrong. Please try again.",
                )
        except Exception:
            logger.exception("Fallback notification also failed")
