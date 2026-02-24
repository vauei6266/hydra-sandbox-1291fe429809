"""Tests for listeners/messages/initiative_clarification.py (Story 5.3)."""

import time
from unittest.mock import Mock, patch

from flows.guided_prompts import PendingClarificationState
from listeners.messages.initiative_clarification import (
    _is_initiative_clarification_reply,
    handle_initiative_clarification_reply,
)


class TestIsInitiativeClarificationReply:
    """Matcher: True only when pending state exists for thread."""

    def test_returns_false_when_bot_message(self):
        message = {"bot_id": "B1", "channel": "C1", "thread_ts": "ts1"}
        assert _is_initiative_clarification_reply(message, {}) is False

    def test_returns_false_when_no_channel(self):
        message = {"channel": None, "thread_ts": "ts1"}
        assert _is_initiative_clarification_reply(message, {}) is False

    def test_returns_false_when_no_thread_ts(self):
        message = {"channel": "C1", "thread_ts": None}
        assert _is_initiative_clarification_reply(message, {}) is False

    def test_returns_true_when_pending_state_exists(self):
        message = {"channel": "C1", "thread_ts": "ts1"}
        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=PendingClarificationState(
                description="x",
                extracted={},
                missing_fields=[],
                field_to_clarify="cross_team_impact",
                channel_id="C1",
                thread_ts="ts1",
                user_id="U1",
            ),
        ):
            assert _is_initiative_clarification_reply(message, {}) is True

    def test_returns_false_when_no_pending_state(self):
        message = {"channel": "C1", "thread_ts": "ts1"}
        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=None,
        ):
            assert _is_initiative_clarification_reply(message, {}) is False


class TestHandleInitiativeClarificationReply:
    """Clarification reply: merge value and proceed to ticket creation."""

    def test_skip_proceeds_with_partial_extraction(self):
        """User types 'skip' → proceeds with current extraction, ticket created."""
        client = Mock()
        message = {
            "channel": "C1",
            "thread_ts": "ts1",
            "user": "U1",
            "text": "skip",
        }
        context = {}
        state = PendingClarificationState(
            description="Add SSO",
            extracted={
                "summary": "Add SSO",
                "problem_statement": "Need auth",
                "description": "OAuth2",
                "tech_stack": ["Python"],
                "cross_team_impact": None,
                "tool_project_type": "Internal",
                "owning_team": None,
            },
            missing_fields=["cross_team_impact"],
            field_to_clarify="cross_team_impact",
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            dedup_results=[],
        )

        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=state,
        ):
            with patch("listeners.messages.initiative_clarification.run_ticket_creation") as mock_create:
                handle_initiative_clarification_reply(
                    message=message,
                    say=Mock(),
                    context=context,
                    client=client,
                )
                time.sleep(0.1)

        mock_create.assert_called_once()
        call_kw = mock_create.call_args.kwargs
        assert call_kw["extraction_result"] is not None
        assert call_kw["extraction_result"].missing_fields == []
        assert call_kw["extraction_result"].extracted.cross_team_impact is None
        assert call_kw["description"] == "Add SSO"

    def test_clarification_reply_merges_and_proceeds(self):
        """User provides clarification → extraction updated, ticket created."""
        client = Mock()
        message = {
            "channel": "C1",
            "thread_ts": "ts1",
            "user": "U1",
            "text": "Multi-team",
        }
        context = {}
        state = PendingClarificationState(
            description="Add SSO",
            extracted={
                "summary": "Add SSO",
                "problem_statement": "Need auth",
                "description": "OAuth2",
                "tech_stack": ["Python"],
                "cross_team_impact": None,
                "tool_project_type": "Internal",
                "owning_team": None,
            },
            missing_fields=["cross_team_impact"],
            field_to_clarify="cross_team_impact",
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            dedup_results=[],
        )

        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=state,
        ):
            with patch("listeners.messages.initiative_clarification.run_ticket_creation") as mock_create:
                handle_initiative_clarification_reply(
                    message=message,
                    say=Mock(),
                    context=context,
                    client=client,
                )
                time.sleep(0.1)

        mock_create.assert_called_once()
        call_kw = mock_create.call_args.kwargs
        assert call_kw["extraction_result"].extracted.cross_team_impact == "Multi-team"
        assert call_kw["extraction_result"].missing_fields == []

    def test_wrong_user_ignored(self):
        """User who did not start flow cannot provide clarification."""
        client = Mock()
        message = {
            "channel": "C1",
            "thread_ts": "ts1",
            "user": "U_OTHER",
            "text": "Multi-team",
        }
        context = {}
        state = PendingClarificationState(
            description="Add SSO",
            extracted={},
            missing_fields=["cross_team_impact"],
            field_to_clarify="cross_team_impact",
            channel_id="C1",
            thread_ts="ts1",
            user_id="U1",
            dedup_results=[],
        )

        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=state,
        ):
            with patch("listeners.messages.initiative_clarification.run_ticket_creation") as mock_create:
                handle_initiative_clarification_reply(
                    message=message,
                    say=Mock(),
                    context=context,
                    client=client,
                )

        mock_create.assert_not_called()
        client.chat_postMessage.assert_called_once()
        assert "Only the person who started" in client.chat_postMessage.call_args.kwargs["text"]

    def test_no_state_returns_early(self):
        """No pending state → handler returns without error."""
        client = Mock()
        message = {"channel": "C1", "thread_ts": "ts1", "user": "U1", "text": "Multi-team"}
        context = {}

        with patch(
            "listeners.messages.initiative_clarification.get_pending_state",
            return_value=None,
        ):
            with patch("listeners.messages.initiative_clarification.run_ticket_creation") as mock_create:
                handle_initiative_clarification_reply(
                    message=message,
                    say=Mock(),
                    context=context,
                    client=client,
                )

        mock_create.assert_not_called()
