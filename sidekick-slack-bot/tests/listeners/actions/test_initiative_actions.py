"""Tests for listeners/actions/initiative_actions.py — dedup button handlers."""

import json
import time
from unittest.mock import Mock, patch

from listeners.actions.initiative_actions import (
    handle_dedup_cancel,
    handle_dedup_create_anyway,
    handle_dedup_view_existing,
    handle_skip_clarification,
)


def _body(action_id: str, value: str, channel_id: str = "C1", message_ts: str = "ts1"):
    """Build minimal block_actions body."""
    return {
        "user": {"id": "U1"},
        "channel": {"id": channel_id},
        "message": {"ts": message_ts},
        "actions": [{"action_id": action_id, "value": value}],
    }


class TestHandleDedupViewExisting:
    def test_posts_link_block_in_thread(self):
        """View existing: posts Block Kit section with descriptive link in thread."""
        ack = Mock()
        client = Mock()
        value = json.dumps({"existing_key": "AIPO-123", "existing_url": "https://jira/browse/AIPO-123"})
        body = _body("dedup_view_existing", value)

        handle_dedup_view_existing(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once()
        call_kw = client.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
        assert "blocks" in call_kw
        assert call_kw["text"] == "https://jira/browse/AIPO-123"

    def test_posts_key_only_when_no_url_configured(self):
        """View existing: when existing_url and JIRA_BASE_URL empty, posts key with message."""
        ack = Mock()
        client = Mock()
        value = json.dumps({"existing_key": "AIPO-456", "existing_url": ""})
        body = _body("dedup_view_existing", value)

        with patch("config.settings.JIRA_BASE_URL", ""):
            handle_dedup_view_existing(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Ticket key: AIPO-456 (configure JIRA_BASE_URL for link)",
        )


class TestHandleDedupCreateAnyway:
    def test_invokes_ticket_creation_in_background(self):
        """Create anyway: ack immediately, invokes run_ticket_creation in background thread."""
        ack = Mock()
        client = Mock()
        value = json.dumps(
            {
                "channel_id": "C1",
                "thread_ts": "ts1",
                "description": "new initiative",
                "user_id": "U1",
                "existing_key": "AIPO-123",
            }
        )
        body = _body("dedup_create_anyway", value)

        with patch("listeners.actions.initiative_actions.run_ticket_creation") as mock_create:
            handle_dedup_create_anyway(ack=ack, body=body, client=client)
            time.sleep(0.1)  # Give background thread time to run

        ack.assert_called_once()
        mock_create.assert_called_once()
        call_kw = mock_create.call_args.kwargs
        assert call_kw["description"] == "new initiative"
        assert call_kw["user_id"] == "U1"
        assert call_kw["channel_id"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
        assert call_kw["dedup_results"] == [{"key": "AIPO-123"}]


class TestHandleDedupCancel:
    def test_posts_cancelled(self):
        """Cancel: posts 'Cancelled.'."""
        ack = Mock()
        client = Mock()
        value = json.dumps({"channel_id": "C1", "thread_ts": "ts1"})
        body = _body("dedup_cancel", value)

        handle_dedup_cancel(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Cancelled.",
        )


class TestEmptyActionsPayload:
    """Empty actions → user gets error feedback (not silent failure)."""

    def test_view_existing_posts_fallback_when_actions_empty(self):
        ack = Mock()
        client = Mock()
        body = {"user": {"id": "U1"}, "channel": {"id": "C1"}, "message": {"ts": "ts1"}, "actions": []}

        handle_dedup_view_existing(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Sorry, something went wrong. Please try again.",
        )

    def test_create_anyway_posts_fallback_when_actions_empty(self):
        ack = Mock()
        client = Mock()
        body = {"user": {"id": "U1"}, "channel": {"id": "C1"}, "message": {"ts": "ts1"}, "actions": []}

        handle_dedup_create_anyway(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Sorry, something went wrong. Please try again.",
        )

    def test_cancel_posts_fallback_when_actions_empty(self):
        ack = Mock()
        client = Mock()
        body = {"user": {"id": "U1"}, "channel": {"id": "C1"}, "message": {"ts": "ts1"}, "actions": []}

        handle_dedup_cancel(ack=ack, body=body, client=client)

        ack.assert_called_once()
        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Sorry, something went wrong. Please try again.",
        )


class TestHandlerExceptionFeedback:
    """When chat_postMessage fails after ack, user gets error feedback."""

    def test_view_existing_posts_fallback_on_exception(self):
        ack = Mock()
        client = Mock()
        client.chat_postMessage.side_effect = Exception("API error")
        value = json.dumps({"existing_key": "AIPO-1", "existing_url": "https://x"})
        body = _body("dedup_view_existing", value)

        handle_dedup_view_existing(ack=ack, body=body, client=client)

        ack.assert_called_once()
        # First call fails; second call is fallback
        assert client.chat_postMessage.call_count == 2
        assert client.chat_postMessage.call_args.kwargs["text"] == "Sorry, something went wrong. Please try again."


class TestAckCompliance:
    """All dedup handlers must ack() within 3s (NFR5)."""

    def test_view_existing_calls_ack(self):
        ack = Mock()
        handle_dedup_view_existing(
            ack=ack,
            body=_body("dedup_view_existing", json.dumps({"existing_key": "AIPO-1", "existing_url": "https://x"})),
            client=Mock(),
        )
        ack.assert_called_once()

    def test_create_anyway_calls_ack(self):
        ack = Mock()
        handle_dedup_create_anyway(
            ack=ack,
            body=_body("dedup_create_anyway", json.dumps({"channel_id": "C1", "thread_ts": "ts1"})),
            client=Mock(),
        )
        ack.assert_called_once()

    def test_cancel_calls_ack(self):
        ack = Mock()
        handle_dedup_cancel(
            ack=ack,
            body=_body("dedup_cancel", json.dumps({"channel_id": "C1", "thread_ts": "ts1"})),
            client=Mock(),
        )
        ack.assert_called_once()


class TestHandleSkipClarification:
    """Story 5.3: Skip guided prompt button. Uses get_pending_state (not button value)."""

    def test_invokes_ticket_creation_with_extraction_result(self):
        """Skip: ack immediately, invokes run_ticket_creation with extraction_result from pending state."""
        from flows.guided_prompts import PendingClarificationState

        ack = Mock()
        client = Mock()
        value = json.dumps({"channel_id": "C1", "thread_ts": "ts1"})  # Minimal; handler uses pending state
        body = {
            "user": {"id": "U1"},
            "channel": {"id": "C1"},
            "message": {"ts": "msg_ts", "thread_ts": "ts1"},  # thread_ts for thread replies
            "actions": [{"action_id": "guided_prompt_skip", "value": value}],
        }

        pending_state = PendingClarificationState(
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

        with patch("listeners.actions.initiative_actions.run_ticket_creation") as mock_create:
            with patch("listeners.actions.initiative_actions.get_pending_state", return_value=pending_state):
                handle_skip_clarification(ack=ack, body=body, client=client)
                time.sleep(0.1)

        ack.assert_called_once()
        mock_create.assert_called_once()
        call_kw = mock_create.call_args.kwargs
        assert call_kw["extraction_result"] is not None
        assert call_kw["extraction_result"].missing_fields == []
        assert call_kw["description"] == "Add SSO"
        assert call_kw["channel_id"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
