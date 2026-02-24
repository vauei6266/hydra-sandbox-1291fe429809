"""Tests for flows/blocks/guided_prompt.py (Story 5.3)."""

from flows.blocks.guided_prompt import (
    ACTION_SKIP_CLARIFICATION,
    build_guided_prompt_blocks,
)


class TestGuidedPromptBlockStructure:
    def test_structure_section_context_divider_actions(self):
        """Structure: section (question) → context → divider → actions."""
        blocks, fallback = build_guided_prompt_blocks(
            question="Is this single team or multi-team?",
            field_name="cross_team_impact",
            channel_id="C1",
            thread_ts="ts1",
            description="Add SSO",
            user_id="U1",
            context_value='{"channel_id":"C1","thread_ts":"ts1"}',
        )
        assert len(blocks) >= 4
        assert blocks[0]["type"] == "section"
        assert blocks[0]["text"]["text"] == "Is this single team or multi-team?"
        assert blocks[1]["type"] == "context"
        assert blocks[2]["type"] == "divider"
        assert blocks[3]["type"] == "actions"
        assert fallback == "Is this single team or multi-team?"

    def test_actions_has_skip_button(self):
        """Actions block has Skip button with correct action_id."""
        blocks, _ = build_guided_prompt_blocks(
            question="What type of tool?",
            field_name="tool_project_type",
            channel_id="C1",
            thread_ts="ts1",
            description="x",
            user_id="U1",
            context_value="{}",
        )
        actions = next(b for b in blocks if b["type"] == "actions")
        assert len(actions["elements"]) == 1
        assert actions["elements"][0]["action_id"] == ACTION_SKIP_CLARIFICATION
        assert actions["elements"][0]["text"]["text"] == "Skip"
