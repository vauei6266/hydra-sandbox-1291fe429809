"""Block Kit builder for discovery results (Story 2.4).

Story 5.4: Feedback buttons for discovery initiatives.
Story 5.5: Labels (Existing solution, Partial overlap, No known solution).
"""

from flows.blocks.feedback_buttons import build_feedback_buttons_for_initiatives

LABEL_DISPLAY = {
    "existing_solution": "Existing solution",
    "partial_overlap": "Partial overlap",
    "no_known_solution": "No known solution",
}


def _format_label(label: str | None) -> str:
    """Return display text for label; empty if unknown."""
    return LABEL_DISPLAY.get(label or "", "")


def build_discovery_blocks(initiatives: list[dict], kb_pages: list[dict]) -> tuple[list[dict], str]:
    """Build Block Kit blocks for discovery results. Returns (blocks, fallback_text)."""
    blocks: list[dict] = []
    if not initiatives and not kb_pages:
        blocks.append(
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "No known solution found."},
            }
        )
        return blocks, "No known solution found."
    lines = []
    for i in initiatives[:7]:
        key = i.get("key", "")
        summary = i.get("summary", "")
        url = i.get("url", "")
        link = f"<{url}|{key}>" if url else key
        label_text = _format_label(i.get("label"))
        suffix = f" ({label_text})" if label_text else ""
        lines.append(f"• {link}: {summary}{suffix}")
    for k in kb_pages[:5]:
        title = k.get("title", "")
        url = k.get("url", "")
        link = f"<{url}|{title}>" if url else title
        label_text = _format_label(k.get("label"))
        suffix = f" ({label_text})" if label_text else ""
        lines.append(f"• KB: {link}{suffix}")
    text = "\n".join(lines) if lines else "No results."
    blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text}})
    blocks.append({"type": "context", "elements": [{"type": "mrkdwn", "text": "Discovery results"}]})
    blocks.append({"type": "divider"})
    actions_el = []
    for i in initiatives[:3]:
        key = i.get("key", "")
        url = i.get("url", "")
        if key and url:
            actions_el.append({"type": "button", "text": {"type": "plain_text", "text": f"View {key}"}, "url": url})
    if actions_el:
        blocks.append({"type": "actions", "elements": actions_el})
    # Story 5.4: Feedback buttons for discovery initiatives
    feedback_blocks = build_feedback_buttons_for_initiatives(initiatives)
    for b in feedback_blocks:
        blocks.append(b.to_dict())
    return blocks, text
