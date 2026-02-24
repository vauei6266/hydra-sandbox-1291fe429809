"""Tests for flows/guided_prompts.py (Story 5.3)."""

from unittest.mock import Mock, patch

from flows.guided_prompts import (
    FIELD_TO_QUESTION,
    clear_pending_state,
    get_pending_state,
    merge_clarification_into_extracted,
    post_guided_prompt,
)
from tools.extraction.extractor import ExtractedInitiative


class TestFieldToQuestion:
    def test_guideable_fields_have_questions(self):
        """All guideable fields have human-friendly questions."""
        assert "cross_team_impact" in FIELD_TO_QUESTION
        assert "tool_project_type" in FIELD_TO_QUESTION
        assert "owning_team" in FIELD_TO_QUESTION
        assert "Is this single team or multi-team?" in FIELD_TO_QUESTION.values()
        assert "What type of tool or project is this?" in FIELD_TO_QUESTION.values()
        assert "Which team will own this?" in FIELD_TO_QUESTION.values()


class TestPostGuidedPrompt:
    def test_posts_when_missing_fields_and_thread_ts(self):
        """Post guided prompt when missing fields and thread_ts provided."""
        client = Mock()
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact=None,
            tool_project_type=None,
            owning_team=None,
        )
        result = post_guided_prompt(
            client=client,
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            description="Add SSO",
            extracted=extracted,
            missing_fields=["cross_team_impact"],
            dedup_results=None,
        )
        assert result is True
        client.chat_postMessage.assert_called_once()
        call_kw = client.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
        assert "blocks" in call_kw
        assert get_pending_state("C1", "ts1", "U1") is not None
        clear_pending_state("C1", "ts1", "U1")

    def test_returns_false_when_no_missing_fields(self):
        """No prompt when missing_fields empty."""
        client = Mock()
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact="Single team",
            tool_project_type="Internal",
            owning_team="Platform",
        )
        result = post_guided_prompt(
            client=client,
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            description="x",
            extracted=extracted,
            missing_fields=[],
        )
        assert result is False
        client.chat_postMessage.assert_not_called()

    def test_returns_false_when_no_thread_ts(self):
        """No prompt when thread_ts empty."""
        client = Mock()
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact=None,
            tool_project_type=None,
            owning_team=None,
        )
        result = post_guided_prompt(
            client=client,
            channel_id="C1",
            thread_ts="",
            user_id="U1",
            description="x",
            extracted=extracted,
            missing_fields=["cross_team_impact"],
        )
        assert result is False
        client.chat_postMessage.assert_not_called()


class TestMergeClarification:
    def test_merge_updates_field(self):
        """merge_clarification_into_extracted updates the specified field."""
        extracted_dict = {
            "summary": "X",
            "problem_statement": "",
            "description": "",
            "tech_stack": [],
            "cross_team_impact": None,
            "tool_project_type": "Internal",
            "owning_team": None,
        }
        merged = merge_clarification_into_extracted(extracted_dict, "cross_team_impact", "Multi-team")
        assert merged.cross_team_impact == "Multi-team"
        assert merged.tool_project_type == "Internal"


class TestGuidedPromptsWithMockedMemory:
    """Test guided prompts with mocked AgentCore memory (Story 5.6)."""

    @patch("flows.guided_prompts.put_session_memory")
    @patch("flows.guided_prompts.get_session_memory")
    def test_post_guided_prompt_stores_state_via_memory_roundtrip(self, mock_get, mock_put):
        """post_guided_prompt stores state; get_pending_state retrieves via memory."""
        from tools.extraction.extractor import ExtractedInitiative

        client = Mock()
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact=None,
            tool_project_type=None,
            owning_team=None,
        )
        stored_state = {}

        def capture_put(*args, **kwargs):
            value = kwargs.get("value") if kwargs else (args[2] if len(args) > 2 else {})
            stored_state.clear()
            stored_state.update(value or {})

        def return_stored(*args, **kwargs):
            return dict(stored_state) if stored_state else None

        mock_put.side_effect = capture_put
        mock_get.side_effect = return_stored

        result = post_guided_prompt(
            client=client,
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            description="Add SSO",
            extracted=extracted,
            missing_fields=["cross_team_impact"],
            dedup_results=None,
        )
        assert result is True
        mock_put.assert_called_once()
        _, kwargs = mock_put.call_args
        assert kwargs["actor_id"] == "U1"
        assert kwargs["session_id"] == "C1_ts1"
        put_value = kwargs["value"]
        assert put_value["field_to_clarify"] == "cross_team_impact"
        assert put_value["user_id"] == "U1"

        state = get_pending_state("C1", "ts1", "U1")
        assert state is not None
        assert state.field_to_clarify == "cross_team_impact"
        assert state.user_id == "U1"
