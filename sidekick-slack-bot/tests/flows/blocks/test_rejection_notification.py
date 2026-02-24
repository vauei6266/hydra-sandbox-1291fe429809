"""Tests for flows/blocks/rejection_notification.py — rejection Block Kit builder (Story 4.3)."""

from flows.blocks.rejection_notification import build_rejection_notification_blocks


def _block_type(block: dict) -> str:
    return block.get("type", "")


class TestRejectionNotificationBlockStructure:
    """Verify action-heavy layout: section → context → divider → actions per AC #1, #2, #3, #4."""

    def test_structure_has_section_context_actions(self):
        """Blocks have section, divider, actions in correct order (AC #3, #4)."""
        blocks, fallback = build_rejection_notification_blocks(
            initiative_key="AIPO-123",
            initiative_url="https://jira/browse/AIPO-123",
            rejection_reason="Duplicate with existing initiative AIPO-100",
            related_initiatives=[],
        )
        types = [_block_type(b) for b in blocks]
        assert "section" in types
        assert "divider" in types
        assert "actions" in types
        # Verify block order: section before divider before actions
        assert types.index("section") < types.index("divider")
        assert types.index("divider") < types.index("actions")
        assert "Declined" in fallback or "declined" in fallback.lower()

    def test_section_contains_rejection_reason(self):
        """Section includes rejection reason text (AC #1)."""
        blocks, _ = build_rejection_notification_blocks(
            initiative_key="AIPO-456",
            initiative_url="https://jira/browse/AIPO-456",
            rejection_reason="Duplicate with AIPO-101; please extend existing initiative instead.",
            related_initiatives=[],
        )
        section = next(b for b in blocks if b.get("type") == "section")
        text = section.get("text", {}).get("text", "")
        assert "Declined" in text
        assert "AIPO-456" in text
        assert "Duplicate" in text or "AIPO-101" in text

    def test_context_includes_alternatives(self):
        """Context includes suggested alternatives when provided (AC #2)."""
        blocks, _ = build_rejection_notification_blocks(
            initiative_key="AIPO-789",
            initiative_url="https://jira/browse/AIPO-789",
            rejection_reason="Out of scope for current quarter",
            related_initiatives=[
                {"key": "AIPO-101", "url": "https://jira/101"},
                {"key": "AIPO-102", "url": "https://jira/102"},
            ],
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        combined = " ".join(ctx_texts)
        assert "AIPO-101" in combined
        assert "AIPO-102" in combined
        assert "alternatives" in combined.lower()

    def test_actions_include_view_alternatives_and_suggested_docs(self):
        """Actions include: View alternatives, Suggested docs (AC #4)."""
        blocks, _ = build_rejection_notification_blocks(
            initiative_key="AIPO-99",
            initiative_url="https://jira/browse/AIPO-99",
            rejection_reason="See alternatives below",
            related_initiatives=[{"key": "AIPO-88", "url": "https://jira/88"}],
            suggested_docs=["https://confluence.example.com/wiki/doc"],
        )
        # Find actions block with link buttons (url); feedback blocks have action_id
        actions_with_links = [
            b for b in blocks if b.get("type") == "actions" and any(e.get("url") for e in b.get("elements", []))
        ]
        assert len(actions_with_links) >= 1
        elements = actions_with_links[0].get("elements", [])
        btn_texts = [e.get("text", {}).get("text", "") for e in elements if e.get("type") == "button"]
        assert any("alternatives" in t.lower() for t in btn_texts)
        assert any("docs" in t.lower() for t in btn_texts)

    def test_context_includes_suggested_docs_when_provided(self):
        """Context includes suggested docs links when provided (AC #2)."""
        blocks, _ = build_rejection_notification_blocks(
            initiative_key="AIPO-111",
            initiative_url="https://jira/browse/AIPO-111",
            rejection_reason="Needs refinement",
            related_initiatives=[],
            suggested_docs=["https://confluence.example.com/wiki/kb/doc-123"],
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        combined = " ".join(ctx_texts)
        assert "confluence" in combined.lower() or "Suggested docs" in combined

    def test_feedback_buttons_added_for_suggested_alternatives(self):
        """Story 5.4: When related_initiatives (suggested alternatives) present, feedback buttons added (AC #1, #4)."""
        blocks, _ = build_rejection_notification_blocks(
            initiative_key="AIPO-99",
            initiative_url="https://jira/browse/AIPO-99",
            rejection_reason="See alternatives below",
            related_initiatives=[
                {"key": "AIPO-101", "url": "https://jira/101"},
                {"key": "AIPO-102", "url": "https://jira/102"},
            ],
        )
        feedback_action_ids = []
        for b in blocks:
            if b.get("type") == "actions":
                for el in b.get("elements", []):
                    aid = el.get("action_id", "")
                    if "linking_feedback_" in aid:
                        feedback_action_ids.append(aid)
        assert len(feedback_action_ids) >= 3
        assert any("thumbs_up" in aid for aid in feedback_action_ids)
        assert any("thumbs_down" in aid for aid in feedback_action_ids)
        assert any("not_relevant" in aid for aid in feedback_action_ids)
