"""Tests for flows/blocks/ticket_confirmation.py — ticket confirmation Block Kit builder (Story 3.4)."""

from flows.blocks.ticket_confirmation import build_ticket_confirmation_blocks


def _block_type(block: dict) -> str:
    return block.get("type", "")


class TestTicketConfirmationBlockStructure:
    """Verify section → context → divider → actions structure per AC #1, #2, #3."""

    def test_structure_section_context_divider_actions(self):
        """Blocks have section, context, divider, actions in order."""
        blocks, fallback = build_ticket_confirmation_blocks(
            ticket_key="AIPO-123",
            ticket_url="https://jira/browse/AIPO-123",
            summary="Add SSO authentication",
            status="Created",
        )
        types = [_block_type(b) for b in blocks]
        assert types == ["section", "context", "divider", "actions"]
        assert "Ticket created" in fallback
        assert "AIPO-123" in fallback

    def test_section_contains_summary(self):
        """Section includes ticket summary."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-456",
            ticket_url="https://jira/browse/AIPO-456",
            summary="SSO authentication feature",
            status="Created",
        )
        section = blocks[0]
        text = section.get("text", {}).get("text", "")
        assert "SSO authentication feature" in text

    def test_context_contains_key_and_status(self):
        """Context includes ticket key and status."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-789",
            ticket_url="https://jira/browse/AIPO-789",
            summary="Test",
            status="Created",
        )
        context = blocks[1]
        elements = context.get("elements", [])
        assert len(elements) >= 1
        ctx_text = elements[0].get("text", "")
        assert "AIPO-789" in ctx_text
        assert "Created" in ctx_text

    def test_actions_has_open_link_button(self):
        """Actions block has LinkButtonElement 'Open AIPO-XXX'."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-99",
            ticket_url="https://jira/browse/AIPO-99",
            summary="Summary",
            status="Created",
        )
        actions = blocks[3]
        assert actions.get("type") == "actions"
        elements = actions.get("elements", [])
        assert len(elements) == 1
        btn = elements[0]
        assert btn.get("type") == "button"
        assert btn.get("url") == "https://jira/browse/AIPO-99"
        assert "Open AIPO-99" in str(btn.get("text", {}).get("text", ""))

    def test_long_summary_truncated(self):
        """Long summary is truncated to MAX_SUMMARY_DISPLAY_LEN."""
        long_summary = "A" * 600
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-1",
            ticket_url="https://x",
            summary=long_summary,
            status="Created",
        )
        section = blocks[0]
        text = section.get("text", {}).get("text", "")
        assert "A" * 500 in text
        assert "…" in text
        assert len(text) < 600

    def test_ticket_url_missing_uses_context_fallback(self):
        """When ticket_url empty, use ContextBlock 'Open X — link unavailable' instead of ActionsBlock."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-42",
            ticket_url="",
            summary="Test",
            status="Created",
        )
        types = [_block_type(b) for b in blocks]
        assert types == ["section", "context", "divider", "context"]
        last = blocks[-1]
        assert last.get("type") == "context"
        txt = last.get("elements", [{}])[0].get("text", "")
        assert "Open AIPO-42" in txt
        assert "link unavailable" in txt


class TestRelatedInitiativesAndDuplicationNote:
    """Test AC #4 (related initiatives) and AC #5 (duplication note)."""

    def test_related_initiatives_added_when_non_empty(self):
        """When related_initiatives non-empty, add context listing them."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-10",
            ticket_url="https://x",
            summary="Test",
            status="Created",
            related_initiatives=[
                {"key": "AIPO-101", "summary": "S1", "url": "https://x/101"},
                {"key": "AIPO-102", "summary": "S2", "url": "https://x/102"},
            ],
        )
        # section, context (meta), divider, [context (related)], actions
        types = [_block_type(b) for b in blocks]
        assert "context" in types
        # Find context block with "Related:"
        related_ctx = None
        for b in blocks:
            if b.get("type") == "context":
                el = b.get("elements", [{}])[0]
                txt = el.get("text", "")
                if "Related:" in txt:
                    related_ctx = txt
                    break
        assert related_ctx is not None
        assert "AIPO-101" in related_ctx
        assert "AIPO-102" in related_ctx

    def test_duplication_note_added_when_flagged(self):
        """When has_duplication_note=true, add context 'Potential overlap'."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-20",
            ticket_url="https://x",
            summary="Test",
            status="Created",
            has_duplication_note=True,
        )
        ctx_texts = [el.get("text", "") for b in blocks if b.get("type") == "context" for el in b.get("elements", [])]
        assert any("Potential overlap" in t and "review suggested" in t for t in ctx_texts)

    def test_without_related_or_duplication_minimal_blocks(self):
        """Without related_initiatives or has_duplication_note, only base 4 blocks."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-1",
            ticket_url="https://x",
            summary="S",
            status="Created",
        )
        assert len(blocks) == 4

    def test_related_initiatives_truncated_to_five(self):
        """Related initiatives limited to 5 per discovery_result pattern."""
        related = [{"key": f"AIPO-{i}", "summary": f"S{i}", "url": f"https://x/{i}"} for i in range(10)]
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-0",
            ticket_url="https://x",
            summary="Test",
            status="Created",
            related_initiatives=related,
        )
        related_ctx = None
        for b in blocks:
            if b.get("type") == "context":
                el = b.get("elements", [{}])[0]
                txt = el.get("text", "")
                if "Related:" in txt:
                    related_ctx = txt
                    break
        assert related_ctx is not None
        assert "+5 more" in related_ctx

    def test_feedback_buttons_added_for_related_initiatives(self):
        """Story 5.4: When related_initiatives present, feedback buttons added (AC #1, #4)."""
        blocks, _ = build_ticket_confirmation_blocks(
            ticket_key="AIPO-10",
            ticket_url="https://x",
            summary="Test",
            status="Created",
            related_initiatives=[
                {"key": "AIPO-101", "summary": "S1", "url": "https://x/101"},
                {"key": "AIPO-102", "summary": "S2", "url": "https://x/102"},
            ],
        )
        actions_blocks = [b for b in blocks if b.get("type") == "actions"]
        # At least Open button + feedback blocks (2 initiatives * 1 actions each = 2 feedback actions)
        assert len(actions_blocks) >= 2
        feedback_action_ids = []
        for ab in actions_blocks:
            for el in ab.get("elements", []):
                aid = el.get("action_id", "")
                if "linking_feedback_" in aid:
                    feedback_action_ids.append(aid)
        assert len(feedback_action_ids) >= 3  # 3 buttons per initiative, 2 initiatives
        assert any("thumbs_up" in aid for aid in feedback_action_ids)
        assert any("thumbs_down" in aid for aid in feedback_action_ids)
        assert any("not_relevant" in aid for aid in feedback_action_ids)
