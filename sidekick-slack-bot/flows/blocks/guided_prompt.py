"""Block Kit builder for guided prompts (Story 5.3).

Structure: section (question) → context → divider → actions (Skip button).
Conversational, minimal prompts aligned to Jira fields.
"""

from slack_sdk.models.blocks import (
    ActionsBlock,
    ButtonElement,
    ContextBlock,
    DividerBlock,
    PlainTextObject,
    SectionBlock,
)

# Action ID for block_actions routing (must match listeners)
ACTION_SKIP_CLARIFICATION = "guided_prompt_skip"

# Max context value length (Slack value limit ~2000; keep safe)
MAX_CONTEXT_VALUE = 500


def _blocks_to_dicts(blocks: list) -> list[dict]:
    """Convert Slack SDK block objects to dicts for API and testing."""
    return [b.to_dict() for b in blocks]


def build_guided_prompt_blocks(
    question: str,
    field_name: str,
    *,
    channel_id: str,
    thread_ts: str,
    description: str,
    user_id: str,
    context_value: str,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for guided prompt message.

    Structure: section (question) → context → divider → actions (Skip).
    Returns (blocks, fallback_text) for chat_postMessage(blocks=..., text=...).

    Args:
        question: Human-friendly question (e.g., "Is this single team or multi-team?")
        field_name: Jira field being clarified (e.g., cross_team_impact)
        channel_id: Slack channel ID
        thread_ts: Slack thread timestamp
        description: User's initiative description (for state)
        user_id: Slack user ID
        context_value: JSON string with full pending state for Skip handler
    """
    section = SectionBlock(text=PlainTextObject(text=question))
    context = ContextBlock(elements=[PlainTextObject(text=f"Clarifying: {field_name}")])
    divider = DividerBlock()

    skip_btn = ButtonElement(
        text=PlainTextObject(text="Skip"),
        action_id=ACTION_SKIP_CLARIFICATION,
        value=(context_value or "")[:MAX_CONTEXT_VALUE],
    )
    actions = ActionsBlock(elements=[skip_btn])
    blocks = [section, context, divider, actions]

    fallback = question
    return _blocks_to_dicts(blocks), fallback
