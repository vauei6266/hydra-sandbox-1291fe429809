"""Block Kit builder for feedback buttons (Story 5.4).

Inline feedback buttons: 👍 Thumbs up, 👎 Thumbs down, "Not relevant".
Action ID pattern: linking_feedback_{initiative_key}_{value} (value: thumbs_up, thumbs_down, not_relevant).
Structure: section → context → divider → actions per Block Kit.
"""

from slack_sdk.models.blocks import (
    ActionsBlock,
    ButtonElement,
    ContextBlock,
    PlainTextObject,
)

# Action ID prefix for block_actions routing
ACTION_ID_PREFIX = "linking_feedback_"

# Slack action_id max length (Block Kit limit)
ACTION_ID_MAX_LENGTH = 255

# Feedback values (must match action_id suffix)
VALUE_THUMBS_UP = "thumbs_up"
VALUE_THUMBS_DOWN = "thumbs_down"
VALUE_NOT_RELEVANT = "not_relevant"


def _sanitize_action_id(key: str) -> str:
    """Sanitize initiative key for action_id (alphanumeric, underscore). Replace - with _."""
    return key.replace("-", "_") if key else ""


def _build_action_id(initiative_key: str, value: str) -> str:
    """Build action_id: linking_feedback_{key}_{value}. Max 255 chars (Slack limit)."""
    sanitized = _sanitize_action_id(initiative_key)
    raw_id = f"{ACTION_ID_PREFIX}{sanitized}_{value}"
    if len(raw_id) > ACTION_ID_MAX_LENGTH:
        # Truncate key part to fit; suffix _value must be preserved
        max_key_len = ACTION_ID_MAX_LENGTH - len(ACTION_ID_PREFIX) - len(value) - 2  # 2 for underscores
        sanitized = sanitized[:max_key_len] if max_key_len > 0 else ""
        raw_id = f"{ACTION_ID_PREFIX}{sanitized}_{value}"
    return raw_id


def build_feedback_buttons_block(initiative_key: str) -> list:
    """Build feedback block: context (prompt) → actions (3 buttons).

    Returns list of Block Kit block objects (ContextBlock, ActionsBlock).
    Max 5 buttons per actions block (Slack limit). We use 3: thumbs up, thumbs down, not relevant.

    Args:
        initiative_key: Jira key (e.g. AIPO-123).
    """
    if not initiative_key:
        return []

    blocks: list = []
    blocks.append(ContextBlock(elements=[PlainTextObject(text=f"Was {initiative_key} helpful? 👍 👎 Not relevant")]))

    buttons = [
        ButtonElement(
            text=PlainTextObject(text="👍"),
            action_id=_build_action_id(initiative_key, VALUE_THUMBS_UP),
        ),
        ButtonElement(
            text=PlainTextObject(text="👎"),
            action_id=_build_action_id(initiative_key, VALUE_THUMBS_DOWN),
        ),
        ButtonElement(
            text=PlainTextObject(text="Not relevant"),
            action_id=_build_action_id(initiative_key, VALUE_NOT_RELEVANT),
        ),
    ]
    blocks.append(ActionsBlock(elements=buttons))

    return blocks


def build_feedback_buttons_for_initiatives(
    initiatives: list[dict],
    *,
    max_initiatives: int = 3,
) -> list:
    """Build feedback blocks for multiple initiatives (compact UX).

    Adds one feedback block (context + actions) per initiative, up to max_initiatives.
    Story: "If many related initiatives, show feedback for top N."

    Args:
        initiatives: List of dicts with key (required).
        max_initiatives: Max initiatives to show feedback for (default 3 for compact UX).
    """
    result: list = []
    for r in initiatives[:max_initiatives]:
        key = r.get("key", "")
        if not key:
            continue
        blocks = build_feedback_buttons_block(key)
        result.extend(blocks)

    return result
