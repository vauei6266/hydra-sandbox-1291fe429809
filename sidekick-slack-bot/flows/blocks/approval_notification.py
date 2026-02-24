"""Block Kit builder for approval notification (Story 4.2).

Structure per AC: section (approval confirmation) → context (standards, blueprints, KB) →
related initiatives (with overlap flag) → actions.
Story 5.4: Feedback buttons for related initiatives.
Returns (blocks, fallback_text) per ticket_confirmation pattern.
"""

from flows.blocks.feedback_buttons import build_feedback_buttons_for_initiatives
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

# Max summary length for section text (Slack block text limit ~3000; use ~500 per ticket_confirmation)
MAX_SUMMARY_DISPLAY_LEN = 500

# Limit related initiatives display (per ticket_confirmation, discovery_result)
MAX_RELATED_DISPLAY = 5


def build_approval_notification_blocks(
    initiative_key: str,
    initiative_url: str,
    summary: str,
    *,
    standards_links: dict[str, str] | None = None,
    blueprint_links: list[str] | None = None,
    kb_references: list[str] | None = None,
    related_initiatives: list[dict] | None = None,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for approval notification (AC #1–#4).

    Structure: section (approval) → context (standards, blueprints, KB) → related initiatives → divider → actions.
    Actions: View standards, Related initiatives, Start implementation.

    Args:
        initiative_key: Jira key (e.g. AIPO-123).
        initiative_url: URL to browse the initiative.
        summary: Initiative summary.
        standards_links: Dict of label -> URL for Green stack / standards links.
        blueprint_links: List of blueprint URLs.
        kb_references: List of KB reference URLs or labels.
        related_initiatives: List of dicts with key, url, potential_overlap.
    """
    standards_links = standards_links or {}
    blueprint_links = blueprint_links or []
    kb_references = kb_references or []
    related_initiatives = related_initiatives or []

    # Section: approval confirmation (AC #1, #2)
    display_summary = (
        summary[:MAX_SUMMARY_DISPLAY_LEN] + ("…" if len(summary) > MAX_SUMMARY_DISPLAY_LEN else "") if summary else ""
    )
    section_text = f"*Approved:* {initiative_key}"
    if display_summary:
        section_text += f"\n{display_summary}"
    section = SectionBlock(text=MarkdownTextObject(text=section_text))

    blocks: list = [section]

    # Context: standards, blueprints, KB refs (AC #2)
    context_parts = []
    if standards_links:
        for label, url in list(standards_links.items())[:5]:
            if url and url.strip():
                context_parts.append(f"<{url}|{label}>")
            else:
                context_parts.append(label)
    if blueprint_links:
        for url in blueprint_links[:3]:
            if url and url.strip():
                context_parts.append(f"<{url}|Blueprint>")
    if kb_references:
        for ref in kb_references[:3]:
            if isinstance(ref, str) and ref.strip():
                if ref.startswith("http"):
                    context_parts.append(f"<{ref}|KB>")
                else:
                    context_parts.append(ref)
    if context_parts:
        blocks.append(ContextBlock(elements=[MarkdownTextObject(text=" · ".join(context_parts))]))

    # Related initiatives with overlap flag (AC #3)
    if related_initiatives:
        parts = []
        for r in related_initiatives[:MAX_RELATED_DISPLAY]:
            key = r.get("key", "")
            if not key:
                continue
            url = r.get("url", "")
            overlap = r.get("potential_overlap", False)
            suffix = " — potential overlap" if overlap else ""
            if url and url.strip():
                parts.append(f"<{url}|{key}>{suffix}")
            else:
                parts.append(f"{key}{suffix}")
        if parts:
            related_text = "Related: " + ", ".join(parts)
            if len(related_initiatives) > MAX_RELATED_DISPLAY:
                related_text += f" (+{len(related_initiatives) - MAX_RELATED_DISPLAY} more)"
            blocks.append(ContextBlock(elements=[MarkdownTextObject(text=related_text)]))
        # Story 5.4: Feedback buttons per related initiative
        feedback_blocks = build_feedback_buttons_for_initiatives(related_initiatives)
        blocks.extend(feedback_blocks)

    blocks.append(DividerBlock())

    # Actions (AC #4): View standards, Related initiatives, Start implementation
    action_elements = []
    standards_url = next((v for v in standards_links.values() if v and v.strip()), None) if standards_links else None
    if standards_url:
        action_elements.append(LinkButtonElement(text="View standards", url=standards_url))
    if related_initiatives:
        first_url = next((r.get("url", "") for r in related_initiatives if r.get("url")), None)
        if first_url:
            action_elements.append(LinkButtonElement(text="Related initiatives", url=first_url))
    if initiative_url:
        action_elements.append(LinkButtonElement(text="Start implementation", url=initiative_url))

    if action_elements:
        blocks.append(ActionsBlock(elements=action_elements[:5]))
    else:
        blocks.append(ContextBlock(elements=[PlainTextObject(text="Start implementation — link unavailable")]))

    fallback = f"Initiative Approved: {initiative_key}"
    return blocks_to_dicts(blocks), fallback
