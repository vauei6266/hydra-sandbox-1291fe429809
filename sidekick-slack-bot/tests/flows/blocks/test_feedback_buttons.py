"""Tests for flows/blocks/feedback_buttons.py — feedback Block Kit builder (Story 5.4)."""

from flows.blocks.feedback_buttons import (
    ACTION_ID_MAX_LENGTH,
    build_feedback_buttons_block,
    build_feedback_buttons_for_initiatives,
)


class TestFeedbackBlockStructure:
    """Verify feedback block structure and action_ids."""

    def test_single_initiative_has_context_and_actions(self):
        """build_feedback_buttons_block returns context + actions blocks."""
        blocks = build_feedback_buttons_block("AIPO-123")
        assert len(blocks) == 2
        d0, d1 = blocks[0].to_dict(), blocks[1].to_dict()
        assert d0.get("type") == "context"
        assert d1.get("type") == "actions"

    def test_action_ids_follow_pattern(self):
        """Action IDs use linking_feedback_{key}_{value} pattern."""
        blocks = build_feedback_buttons_block("AIPO-456")
        actions_dict = blocks[1].to_dict()
        elements = actions_dict.get("elements", [])
        assert len(elements) == 3

        action_ids = [e.get("action_id", "") for e in elements]
        assert any("linking_feedback_" in aid for aid in action_ids)
        assert any("thumbs_up" in aid for aid in action_ids)
        assert any("thumbs_down" in aid for aid in action_ids)
        assert any("not_relevant" in aid for aid in action_ids)

    def test_action_id_sanitizes_hyphen(self):
        """Initiative key with hyphen is sanitized to underscore in action_id."""
        blocks = build_feedback_buttons_block("AIPO-789")
        actions_dict = blocks[1].to_dict()
        for el in actions_dict.get("elements", []):
            assert "linking_feedback_AIPO_789_" in el.get("action_id", "")

    def test_three_buttons_thumbs_up_down_not_relevant(self):
        """Exactly 3 buttons: 👍, 👎, Not relevant."""
        blocks = build_feedback_buttons_block("AIPO-1")
        actions_dict = blocks[1].to_dict()
        texts = [e.get("text", {}).get("text", "") for e in actions_dict.get("elements", [])]
        assert "👍" in texts
        assert "👎" in texts
        assert "Not relevant" in texts

    def test_empty_key_returns_empty_list(self):
        """Empty initiative_key returns no blocks."""
        blocks = build_feedback_buttons_block("")
        assert blocks == []

    def test_action_id_truncated_when_key_exceeds_slack_limit(self):
        """Very long initiative keys are truncated to fit Slack 255-char action_id limit."""
        long_key = "AIPO-" + "x" * 300  # Exceeds limit when combined with prefix/suffix
        blocks = build_feedback_buttons_block(long_key)
        assert len(blocks) == 2
        actions_dict = blocks[1].to_dict()
        for el in actions_dict.get("elements", []):
            aid = el.get("action_id", "")
            assert len(aid) <= ACTION_ID_MAX_LENGTH
            assert aid.endswith("_thumbs_up") or aid.endswith("_thumbs_down") or aid.endswith("_not_relevant")


class TestFeedbackForMultipleInitiatives:
    """Verify build_feedback_buttons_for_initiatives."""

    def test_returns_blocks_per_initiative(self):
        """One feedback block (context+actions) per initiative, up to max_initiatives."""
        initiatives = [
            {"key": "AIPO-101"},
            {"key": "AIPO-102"},
        ]
        blocks = build_feedback_buttons_for_initiatives(initiatives)
        # 2 initiatives * 2 blocks each = 4 blocks
        assert len(blocks) == 4

    def test_limits_to_max_initiatives(self):
        """Respects max_initiatives (default 3)."""
        initiatives = [{"key": f"AIPO-{i}"} for i in range(5)]
        blocks = build_feedback_buttons_for_initiatives(initiatives)
        # 3 initiatives * 2 blocks = 6 blocks
        assert len(blocks) == 6

    def test_skips_initiatives_without_key(self):
        """Initiatives without key are skipped."""
        initiatives = [
            {"key": "AIPO-1"},
            {"key": ""},
            {"url": "https://x"},
        ]
        blocks = build_feedback_buttons_for_initiatives(initiatives)
        # Only AIPO-1 gets feedback
        assert len(blocks) == 2
