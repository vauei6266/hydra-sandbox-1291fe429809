from slack_bolt import Ack
from slack_sdk import WebClient

from config.logging import audit_log, get_logger

logger = get_logger(__name__)


def discover_shortcut_callback(body: dict, ack: Ack, client: WebClient):
    """Handle the global 'Discover' shortcut — open a modal with query input."""
    try:
        ack()
        user_id = body.get("user", {}).get("id", "unknown")
        audit_log(logger, "search", actor_id=user_id, status="started", message="Discovery shortcut triggered")
        client.views_open(
            trigger_id=body["trigger_id"],
            view={
                "type": "modal",
                "callback_id": "discover_view",
                "title": {"type": "plain_text", "text": "Discover"},
                "submit": {"type": "plain_text", "text": "Search"},
                "blocks": [
                    {
                        "type": "input",
                        "block_id": "query_block",
                        "element": {
                            "type": "plain_text_input",
                            "action_id": "query_input",
                            "placeholder": {"type": "plain_text", "text": "e.g., Is there a tool for feature flags?"},
                        },
                        "label": {"type": "plain_text", "text": "What are you looking for?"},
                    },
                    {
                        "type": "input",
                        "block_id": "channel_block",
                        "element": {
                            "type": "conversations_select",
                            "action_id": "channel_select",
                            "default_to_current_conversation": True,
                        },
                        "label": {"type": "plain_text", "text": "Post results to"},
                        "optional": True,
                    },
                ],
            },
        )
    except Exception:
        logger.exception("discover_shortcut handler failed")
