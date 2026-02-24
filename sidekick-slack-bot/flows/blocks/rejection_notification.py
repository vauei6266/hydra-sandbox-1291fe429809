"""Block Kit builder for rejection notification (Story 4.3).

Structure per AC: section (rejection reason) → context (alternatives, docs) → divider → actions.
Story 5.4: Feedback buttons for suggested alternatives.
Returns (blocks, fallback_text) per approval_notification pattern.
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

# Limit related initiatives display (per ticket_confirmation, approval_notification)
MAX_RELATED_DISPLAY = 5


def build_rejection_notification_blocks(
    initiative_key: str,
    initiative_url: str,
    rejection_reason: str,
    *,
    related_initiatives: list[dict] | None = None,
    suggested_docs: list[str] | None = None,
) -> tuple[list[dict], str]:
    """Build Block Kit blocks for rejection notification (AC #1–#4).

    Structure: section (rejection reason) → context (alternatives, links) → divider → actions.
    Actions: View alternatives, Suggested docs.
    Tone: helpful, non-bureaucratic (AC #5).

    Args:
        initiative_key: Jira key (e.g. AIPO-123).
        initiative_url: URL to browse the initiative.
        rejection_reason: Reason for rejection (from resolution + last_comment).
        related_initiatives: List of dicts with key, url for suggested alternatives.
        suggested_docs: List of KB/doc URLs or labels.
    """
    related_initiatives = related_initiatives or []
    suggested_docs = suggested_docs or []

    # Section: rejection reason (AC #1)
    display_reason = (
        rejection_reason[:MAX_SUMMARY_DISPLAY_LEN] + ("…" if len(rejection_reason) > MAX_SUMMARY_DISPLAY_LEN else "")
        if rejection_reason
        else "Your initiative was declined."
    )
    section_text = f"*Declined:* {initiative_key}\n{display_reason}"
    section = SectionBlock(text=MarkdownTextObject(text=section_text))

    blocks: list = [section]

    # Context: alternatives, suggested docs (AC #2)
    context_parts = []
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
            alt_text = "Suggested alternatives: " + ", ".join(parts)
            if len(related_initiatives) > MAX_RELATED_DISPLAY:
                alt_text += f" (+{len(related_initiatives) - MAX_RELATED_DISPLAY} more)"
            context_parts.append(alt_text)
    # Story 5.4: Feedback buttons for suggested alternatives
    feedback_blocks = build_feedback_buttons_for_initiatives(related_initiatives) if related_initiatives else []
    if suggested_docs:
        for ref in suggested_docs[:3]:
            if isinstance(ref, str) and ref.strip():
                if ref.startswith("http"):
                    context_parts.append(f"<{ref}|Suggested docs>")
                else:
                    context_parts.append(ref)
    if context_parts:
        blocks.append(ContextBlock(elements=[MarkdownTextObject(text=" · ".join(context_parts))]))
    blocks.extend(feedback_blocks)

    blocks.append(DividerBlock())

    # Actions (AC #4): View alternatives, Suggested docs
    action_elements = []
    first_related_url = next((r.get("url", "") for r in related_initiatives if r.get("url")), None)
    if first_related_url:
        action_elements.append(LinkButtonElement(text="View alternatives", url=first_related_url))
    doc_url = next((u for u in suggested_docs if isinstance(u, str) and u.strip().startswith("http")), None)
    if doc_url:
        action_elements.append(LinkButtonElement(text="Suggested docs", url=doc_url))
    # Fallback: link to declined initiative when no alternatives/docs
    if not action_elements and initiative_url:
        action_elements.append(LinkButtonElement(text="View initiative", url=initiative_url))

    if action_elements:
        blocks.append(ActionsBlock(elements=action_elements[:5]))
    else:
        blocks.append(ContextBlock(elements=[PlainTextObject(text="View alternatives — link unavailable")]))

    fallback = f"Initiative Declined: {initiative_key}"
    return blocks_to_dicts(blocks), fallback
