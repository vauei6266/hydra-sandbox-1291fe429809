from slack_bolt import Ack
from slack_sdk import WebClient

from config.logging import audit_log, get_logger

logger = get_logger(__name__)


def new_initiative_shortcut_callback(body: dict, ack: Ack, client: WebClient):
    """Handle the global 'New Initiative' shortcut — open modal for free-text description."""
    try:
        ack()
        user_id = body.get("user", {}).get("id", "unknown")
        audit_log(logger, "nl_extraction", actor_id=user_id, status="started", message="New Initiative shortcut triggered")
        client.views_open(
            trigger_id=body["trigger_id"],
            view={
                "type": "modal",
                "callback_id": "new_initiative_view",
                "title": {"type": "plain_text", "text": "New Initiative"},
                "submit": {"type": "plain_text", "text": "Submit"},
                "blocks": [
                    {
                        "type": "input",
                        "block_id": "description_block",
                        "element": {
                            "type": "plain_text_input",
                            "action_id": "description_input",
                            "multiline": True,
                            "min_length": 1,
                            "placeholder": {
                                "type": "plain_text",
                                "text": "e.g., I need a tool to manage feature flags across services",
                            },
                        },
                        "label": {"type": "plain_text", "text": "Describe your initiative in a few sentences"},
                    },
                    {
                        "type": "input",
                        "block_id": "channel_block",
                        "element": {
                            "type": "conversations_select",
                            "action_id": "channel_select",
                            "default_to_current_conversation": True,
                        },
                        "label": {"type": "plain_text", "text": "Post confirmation to"},
                        "optional": True,
                    },
                ],
            },
        )
    except Exception:
        logger.exception("new_initiative_shortcut handler failed")
        fallback_user_id = body.get("user", {}).get("id")
        channel_id = body.get("channel", {}).get("id") if isinstance(body.get("channel"), dict) else None
        if channel_id and fallback_user_id:
            try:
                client.chat_postEphemeral(
                    channel=channel_id,
                    user=fallback_user_id,
                    text="Sorry, something went wrong opening the form. Please try again.",
                )
            except Exception:
                logger.exception("Failed to post shortcut error fallback")
