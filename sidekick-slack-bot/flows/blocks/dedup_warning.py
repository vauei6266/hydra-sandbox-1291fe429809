"""Block Kit builder for deduplication warning (Story 3.2).

Structure per Architecture/UX: section → context → divider → actions.
Buttons: View existing, Create anyway, Cancel (interactive ButtonElement, not LinkButtonElement).
"""

import json

from slack_sdk.models.blocks import (
    ActionsBlock,
    ButtonElement,
    ContextBlock,
    DividerBlock,
    MarkdownTextObject,
    PlainTextObject,
    SectionBlock,
)

# Action IDs for block_actions routing (must match listeners/actions/initiative_actions.py)
ACTION_VIEW_EXISTING = "dedup_view_existing"
ACTION_CREATE_ANYWAY = "dedup_create_anyway"
ACTION_CANCEL = "dedup_cancel"

# Max description length in button value (Slack value limit ~2000; keep safe)
MAX_DESCRIPTION_IN_VALUE = 500

# Max summary length for section text (Slack block text limit ~3000; keep safe)
MAX_SUMMARY_DISPLAY_LEN = 500


def _blocks_to_dicts(blocks: list) -> list[dict]:
    """Convert Slack SDK block objects to dicts for API and testing."""
    return [b.to_dict() for b in blocks]


def build_dedup_warning_blocks(
    existing_key: str,
    existing_url: str,
    summary: str,
    *,
    channel_id: str,
    thread_ts: str,
    description: str,
    user_id: str,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for dedup warning message.

    Structure: section → divider → actions with View existing, Create anyway, Cancel.
    Returns (blocks, fallback_text) for chat_postMessage(blocks=..., text=...).

    Args:
        existing_key: Jira key (e.g. AIPO-123).
        existing_url: URL to browse existing ticket.
        summary: Existing initiative summary.
        channel_id: Slack channel ID for action handlers.
        thread_ts: Slack thread timestamp.
        description: User's initiative description (passed to Create anyway handler).
        user_id: Slack user ID.
    """
    section_text = f"Similar initiative exists: *{existing_key}*. Create anyway or view existing?"
    if summary:
        truncated = (summary[:MAX_SUMMARY_DISPLAY_LEN] + "…") if len(summary) > MAX_SUMMARY_DISPLAY_LEN else summary
        section_text += f"\n_{truncated}_"

    section = SectionBlock(text=MarkdownTextObject(text=section_text))
    context = ContextBlock(elements=[MarkdownTextObject(text=f"Existing: {existing_key}")])
    divider = DividerBlock()

    # View existing: value = existing_key (handler builds link from key/url)
    view_value = json.dumps({"existing_key": existing_key, "existing_url": existing_url})

    # Create anyway / Cancel: pass flow context for handlers (existing_key for potential-duplicate label)
    context_value = json.dumps(
        {
            "channel_id": channel_id,
            "thread_ts": thread_ts,
            "description": (description or "")[:MAX_DESCRIPTION_IN_VALUE],
            "user_id": user_id,
            "existing_key": existing_key,
        }
    )

    view_btn = ButtonElement(
        text=PlainTextObject(text="View existing"),
        action_id=ACTION_VIEW_EXISTING,
        value=view_value,
    )
    create_btn = ButtonElement(
        text=PlainTextObject(text="Create anyway"),
        action_id=ACTION_CREATE_ANYWAY,
        value=context_value,
    )
    cancel_btn = ButtonElement(
        text=PlainTextObject(text="Cancel"),
        action_id=ACTION_CANCEL,
        value=context_value,
    )

    actions = ActionsBlock(elements=[view_btn, create_btn, cancel_btn])
    blocks = [section, context, divider, actions]

    fallback = f"Similar initiative exists: {existing_key}. Create anyway or view existing?"
    return _blocks_to_dicts(blocks), fallback
