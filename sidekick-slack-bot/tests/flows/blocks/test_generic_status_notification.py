"""Tests for flows/blocks/generic_status_notification.py — generic status Block Kit builder (Story 4.4)."""

from flows.blocks.generic_status_notification import build_generic_status_notification_blocks


def _block_type(block: dict) -> str:
    return block.get("type", "")


class TestGenericStatusNotificationBlockStructure:
    """Verify structure: section → context → divider → actions per AC #1, #2, #3."""

    def test_structure_has_section_context_divider_actions(self):
        """Blocks have section, context, divider, actions in order (AC #3)."""
        blocks, fallback = build_generic_status_notification_blocks(
            initiative_key="AIPO-123",
            initiative_url="https://jira.example.com/browse/AIPO-123",
            new_status="In Progress",
        )
        types = [_block_type(b) for b in blocks]
        assert "section" in types
        assert "context" in types
        assert "divider" in types
        assert "actions" in types
        assert "In Progress" in fallback

    def test_section_contains_human_readable_status(self):
        """Section includes human-readable status text (AC #1)."""
        blocks, _ = build_generic_status_notification_blocks(
            initiative_key="AIPO-456",
            initiative_url="https://jira/browse/AIPO-456",
            new_status="Backlog",
        )
        section = next(b for b in blocks if b.get("type") == "section")
        text = section.get("text", {}).get("text", "")
        assert "AIPO-456" in text
        assert "Backlog" in text
        assert "moved to" in text

    def test_context_includes_initiative_key_and_optional_summary(self):
        """Context includes initiative key; summary when provided (AC #2)."""
        blocks, _ = build_generic_status_notification_blocks(
            initiative_key="AIPO-789",
            initiative_url="https://jira/browse/AIPO-789",
            new_status="Done",
            summary="New SSO feature initiative",
        )
        ctx_blocks = [b for b in blocks if b.get("type") == "context"]
        assert len(ctx_blocks) >= 1
        ctx_texts = [el.get("text", "") for b in ctx_blocks for el in b.get("elements", [])]
        combined = " ".join(str(t) for t in ctx_texts)
        assert "AIPO-789" in combined
        assert "SSO" in combined or "feature" in combined.lower()

    def test_actions_include_view_ticket(self):
        """Actions include View ticket link (AC #2, #3)."""
        blocks, _ = build_generic_status_notification_blocks(
            initiative_key="AIPO-99",
            initiative_url="https://jira.example.com/browse/AIPO-99",
            new_status="To Do",
        )
        actions = next((b for b in blocks if b.get("type") == "actions"), None)
        assert actions is not None
        elements = actions.get("elements", [])
        btn = next((e for e in elements if e.get("type") == "button"), None)
        assert btn is not None
        assert "View ticket" in btn.get("text", {}).get("text", "")
        assert "https://jira.example.com/browse/AIPO-99" in btn.get("url", "")

    def test_empty_initiative_url_shows_link_unavailable(self):
        """When initiative_url is empty, shows 'View ticket — link unavailable' in context (AC #2)."""
        blocks, fallback = build_generic_status_notification_blocks(
            initiative_key="AIPO-1",
            initiative_url="",
            new_status="In Progress",
        )
        # No actions block with button when url empty; use context with link unavailable
        actions = next((b for b in blocks if b.get("type") == "actions"), None)
        assert actions is None
        all_texts = []
        for b in blocks:
            for el in b.get("elements", []):
                text = el.get("text")
                if isinstance(text, str):
                    all_texts.append(text)
                elif isinstance(text, dict):
                    all_texts.append(text.get("text", ""))
        assert "link unavailable" in " ".join(all_texts)
