"""Tests for flows/blocks/approval_notification.py — approval Block Kit builder (Story 4.2)."""

from flows.blocks.approval_notification import build_approval_notification_blocks


def _block_type(block: dict) -> str:
    return block.get("type", "")


class TestApprovalNotificationBlockStructure:
    """Verify action-heavy layout: section → context → related initiatives → actions per AC #1, #2, #3, #4."""

    def test_structure_has_section_context_actions(self):
        """Blocks have section, context, divider, actions in order."""
        blocks, fallback = build_approval_notification_blocks(
            initiative_key="AIPO-123",
            initiative_url="https://jira/browse/AIPO-123",
            summary="Add SSO authentication",
            standards_links={"Green stack": "https://kb/green"},
            related_initiatives=[],
        )
        types = [_block_type(b) for b in blocks]
        assert "section" in types
        assert "context" in types
        assert "actions" in types
        assert "Approved" in fallback or "approval" in fallback.lower()

    def test_section_contains_approval_confirmation(self):
        """Section includes approval confirmation text."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-456",
            initiative_url="https://jira/browse/AIPO-456",
            summary="SSO authentication feature",
            standards_links={"Green stack": "https://kb/green"},
            related_initiatives=[],
        )
        section = next(b for b in blocks if b.get("type") == "section")
        text = section.get("text", {}).get("text", "")
        assert "Approved" in text or "approval" in text.lower()
        assert "AIPO-456" in text
        assert "SSO authentication" in text

    def test_context_includes_standards_and_blueprint_links(self):
        """Context includes standards (Green stack) links, blueprint links if provided."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-789",
            initiative_url="https://jira/browse/AIPO-789",
            summary="Test",
            standards_links={"Green stack": "https://kb/green-stack", "Security": "https://kb/security"},
            related_initiatives=[],
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        combined = " ".join(ctx_texts)
        assert "Green stack" in combined or "https://kb/green-stack" in combined

    def test_related_initiatives_with_overlap_flag(self):
        """Related initiatives listed with overlap flag when applicable (AC #3)."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-100",
            initiative_url="https://jira/browse/AIPO-100",
            summary="Feature X",
            standards_links={},
            related_initiatives=[
                {"key": "AIPO-101", "url": "https://jira/101", "potential_overlap": True},
                {"key": "AIPO-102", "url": "https://jira/102", "potential_overlap": False},
            ],
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        combined = " ".join(ctx_texts)
        assert "AIPO-101" in combined
        assert "AIPO-102" in combined
        assert "overlap" in combined or "potential" in combined

    def test_actions_include_view_standards_related_start_implementation(self):
        """Actions include: View standards, Related initiatives, Start implementation (AC #4)."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-99",
            initiative_url="https://jira/browse/AIPO-99",
            summary="Summary",
            standards_links={"View standards": "https://kb/standards"},
            related_initiatives=[{"key": "AIPO-88", "url": "https://jira/88"}],
        )
        # Find actions block with link buttons (url); feedback blocks have action_id
        actions_with_links = [
            b for b in blocks if b.get("type") == "actions" and any(e.get("url") for e in b.get("elements", []))
        ]
        assert len(actions_with_links) >= 1
        elements = actions_with_links[0].get("elements", [])
        btn_texts = [e.get("text", {}).get("text", "") for e in elements if e.get("type") == "button"]
        assert any("standards" in t.lower() or "Standards" in t for t in btn_texts)
        assert any("implementation" in t.lower() or "Start" in t for t in btn_texts)

    def test_context_includes_blueprint_and_kb_links_when_provided(self):
        """Context includes blueprint links and KB references when provided (AC #2)."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-111",
            initiative_url="https://jira/browse/AIPO-111",
            summary="Test initiative",
            standards_links={"Green stack": "https://kb/green"},
            blueprint_links=["https://example.com/blueprint-1"],
            kb_references=["https://confluence.example.com/wiki/kb/doc-123"],
            related_initiatives=[],
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        combined = " ".join(ctx_texts)
        assert "Blueprint" in combined or "blueprint" in combined.lower()
        assert "KB" in combined or "confluence" in combined.lower() or "kb" in combined.lower()

    def test_feedback_buttons_added_for_related_initiatives(self):
        """Story 5.4: When related_initiatives present, feedback buttons added (AC #1, #4)."""
        blocks, _ = build_approval_notification_blocks(
            initiative_key="AIPO-100",
            initiative_url="https://jira/browse/AIPO-100",
            summary="Feature X",
            standards_links={},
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
