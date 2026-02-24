"""Block Kit builder for generic status notification (Story 4.4).

Structure per AC: section (status update text) → context (initiative key, optional summary) →
divider → actions.
Returns (blocks, fallback_text) per approval_notification/rejection_notification pattern.
"""

from flows.blocks.utils import blocks_to_dicts
from slack_sdk.models.blocks import (
    ActionsBlock,
    ContextBlock,
    DividerBlock,
    LinkButtonElement,
    MarkdownTextObject,
    PlainTextObject,
    SectionBlock,
)

# Max summary length for context (Slack block text limit ~3000; use ~500 per ticket_confirmation)
MAX_SUMMARY_DISPLAY_LEN = 500


def build_generic_status_notification_blocks(
    initiative_key: str,
    initiative_url: str,
    new_status: str,
    *,
    summary: str | None = None,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for generic status notification (AC #1–#3).

    Structure: section (status update text) → context (key, optional summary) → divider → actions.
    Actions: View ticket.

    Args:
        initiative_key: Jira key (e.g. AIPO-123).
        initiative_url: URL to browse the initiative.
        new_status: Human-readable status from Jira (e.g. In Progress, Backlog, Done).
        summary: Optional initiative summary for context.
    """
    # Section: human-readable status update (AC #1)
    status_text = f"*{initiative_key}* moved to {new_status}"
    section = SectionBlock(text=MarkdownTextObject(text=status_text))
    blocks: list = [section]

    # Context: initiative key, optional summary (AC #2)
    context_parts = [initiative_key]
    if summary and summary.strip():
        display_summary = summary[:MAX_SUMMARY_DISPLAY_LEN] + ("…" if len(summary) > MAX_SUMMARY_DISPLAY_LEN else "")
        context_parts.append(display_summary)
    blocks.append(ContextBlock(elements=[PlainTextObject(text=" · ".join(context_parts))]))

    blocks.append(DividerBlock())

    # Actions (AC #3): View ticket
    if initiative_url:
        blocks.append(ActionsBlock(elements=[LinkButtonElement(text="View ticket", url=initiative_url)]))
    else:
        blocks.append(ContextBlock(elements=[PlainTextObject(text="View ticket — link unavailable")]))

    fallback = f"{initiative_key} moved to {new_status}"
    return blocks_to_dicts(blocks), fallback
