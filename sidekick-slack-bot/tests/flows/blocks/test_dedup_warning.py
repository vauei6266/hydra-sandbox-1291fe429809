"""Tests for flows/blocks/dedup_warning.py — dedup warning Block Kit builder."""

from flows.blocks.dedup_warning import (
    ACTION_CANCEL,
    ACTION_CREATE_ANYWAY,
    ACTION_VIEW_EXISTING,
    build_dedup_warning_blocks,
)


def _block_type(block: dict) -> str:
    return block.get("type", "")


def _get_action_ids(blocks: list[dict]) -> list[str]:
    """Extract action_ids from all button elements in actions blocks."""
    ids = []
    for b in blocks:
        if b.get("type") == "actions":
            for el in b.get("elements", []):
                aid = el.get("action_id")
                if aid:
                    ids.append(aid)
    return ids


class TestDedupBlockStructure:
    """Verify section → divider → actions structure per AC #1, #2."""

    def test_structure_section_context_divider_actions(self):
        """Blocks have section, context, divider, actions in order (Architecture/UX compliance)."""
        blocks, fallback = build_dedup_warning_blocks(
            existing_key="AIPO-123",
            existing_url="https://jira/browse/AIPO-123",
            summary="Existing initiative",
            channel_id="C1",
            thread_ts="ts1",
            description="New initiative description",
            user_id="U1",
        )
        types = [_block_type(b) for b in blocks]
        assert types == ["section", "context", "divider", "actions"]
        assert "Similar initiative exists" in fallback
        assert "AIPO-123" in fallback

    def test_section_text_includes_key_and_summary(self):
        """Section includes key and optional summary."""
        blocks, _ = build_dedup_warning_blocks(
            existing_key="AIPO-456",
            existing_url="https://jira/browse/AIPO-456",
            summary="SSO authentication feature",
            channel_id="C1",
            thread_ts="ts1",
            description="auth",
            user_id="U1",
        )
        section = blocks[0]
        text = section.get("text", {}).get("text", "")
        assert "AIPO-456" in text
        assert "Create anyway or view existing" in text
        assert "SSO authentication feature" in text

    def test_long_summary_truncated(self):
        """Long summary is truncated to MAX_SUMMARY_DISPLAY_LEN to avoid Slack limit."""
        long_summary = "A" * 600
        blocks, _ = build_dedup_warning_blocks(
            existing_key="AIPO-1",
            existing_url="https://x",
            summary=long_summary,
            channel_id="C1",
            thread_ts="ts1",
            description="test",
            user_id="U1",
        )
        section = blocks[0]
        text = section.get("text", {}).get("text", "")
        assert "A" * 500 in text
        assert "…" in text
        assert len(text) < 600

    def test_three_buttons_with_correct_action_ids(self):
        """Actions block has View existing, Create anyway, Cancel with correct action_ids."""
        blocks, _ = build_dedup_warning_blocks(
            existing_key="AIPO-1",
            existing_url="https://x",
            summary="",
            channel_id="C1",
            thread_ts="ts1",
            description="test",
            user_id="U1",
        )
        action_ids = _get_action_ids(blocks)
        assert action_ids == [ACTION_VIEW_EXISTING, ACTION_CREATE_ANYWAY, ACTION_CANCEL]
