"""Block Kit builder for ticket confirmation (Story 3.4).

Structure per AC #1: section (summary) → context (metadata) → divider → actions.
Story 5.4: Feedback buttons for related initiatives.
Returns (blocks, fallback_text) per existing pattern (discovery_result.py, dedup_warning.py).
"""

from flows.blocks.feedback_buttons import build_feedback_buttons_for_initiatives
from slack_sdk.models.blocks import (
    ActionsBlock,
    ContextBlock,
    DividerBlock,
    LinkButtonElement,
    MarkdownTextObject,
    PlainTextObject,
    SectionBlock,
)

# Max summary length for section text (Slack block text limit ~3000; use ~500 per dedup_warning pattern)
MAX_SUMMARY_DISPLAY_LEN = 500

# Limit related initiatives display (per discovery_result pattern)
MAX_RELATED_DISPLAY = 5


def _blocks_to_dicts(blocks: list) -> list[dict]:
    """Convert Slack SDK block objects to dicts for API and testing."""
    return [b.to_dict() for b in blocks]


def build_ticket_confirmation_blocks(
    ticket_key: str,
    ticket_url: str,
    summary: str,
    status: str,
    *,
    related_initiatives: list[dict] | None = None,
    has_duplication_note: bool = False,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for ticket creation confirmation.

    Structure: section (summary) → context (ticket key, status) → divider → actions.
    Optional: related initiatives context, duplication note context.
    Returns (blocks, fallback_text) for chat_postMessage(blocks=..., text=...).

    Args:
        ticket_key: Jira key (e.g. AIPO-123).
        ticket_url: URL to browse the ticket.
        summary: Extracted initiative summary.
        status: Ticket status from Jira or "Created".
        related_initiatives: List of dicts with key, summary, url (optional).
        has_duplication_note: True if potential-duplicate label was applied.
    """
    related_initiatives = related_initiatives if related_initiatives is not None else []

    # Section: summary (truncate if needed)
    display_summary = summary if summary else "(No summary)"
    if len(display_summary) > MAX_SUMMARY_DISPLAY_LEN:
        display_summary = display_summary[:MAX_SUMMARY_DISPLAY_LEN] + "…"
    section = SectionBlock(text=MarkdownTextObject(text=display_summary))

    # Context: ticket key, status
    meta_parts = [ticket_key] if ticket_key else []
    if status:
        meta_parts.append(status)
    meta_text = " · ".join(meta_parts) if meta_parts else "Ticket created"
    context_elements = [PlainTextObject(text=meta_text)]

    blocks: list = [section, ContextBlock(elements=context_elements), DividerBlock()]

    # Related initiatives (AC #4) — links when url available (Tech Reqs)
    if related_initiatives:
        parts = []
        for r in related_initiatives[:MAX_RELATED_DISPLAY]:
            key = r.get("key", "")
            if not key:
                continue
            url = r.get("url", "")
            if url and url.strip():
                parts.append(f"<{url}|{key}>")
            else:
                parts.append(key)
        if parts:
            related_text = "Related: " + ", ".join(parts)
            if len(related_initiatives) > MAX_RELATED_DISPLAY:
                related_text += f" (+{len(related_initiatives) - MAX_RELATED_DISPLAY} more)"
            blocks.append(ContextBlock(elements=[MarkdownTextObject(text=related_text)]))
        # Story 5.4: Feedback buttons per related initiative
        feedback_blocks = build_feedback_buttons_for_initiatives(related_initiatives)
        blocks.extend(feedback_blocks)

    # Duplication note (AC #5)
    if has_duplication_note:
        blocks.append(
            ContextBlock(elements=[PlainTextObject(text="Potential overlap with existing initiatives — review suggested")])
        )

    # Actions: Open AIPO-XXX link (AC #3)
    btn_text = f"Open {ticket_key}" if ticket_key else "Open ticket"
    if ticket_url:
        button = LinkButtonElement(text=btn_text, url=ticket_url)
        blocks.append(ActionsBlock(elements=[button]))
    else:
        blocks.append(ContextBlock(elements=[PlainTextObject(text=f"{btn_text} — link unavailable")]))

    fallback = f"Ticket created: {ticket_key}" if ticket_key else "Ticket created"
    return _blocks_to_dicts(blocks), fallback
