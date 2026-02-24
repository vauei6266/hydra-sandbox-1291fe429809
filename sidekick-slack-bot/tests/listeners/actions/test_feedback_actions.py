"""Tests for listeners/actions/feedback_actions.py — linking feedback handler (Story 5.4)."""

from unittest.mock import Mock, patch

from listeners.actions.feedback_actions import handle_linking_feedback


def _body(action_id: str, user_id: str = "U123"):
    """Build minimal block_actions body for feedback."""
    return {
        "user": {"id": user_id},
        "channel": {"id": "C1"},
        "message": {"ts": "ts1"},
        "actions": [{"action_id": action_id}],
    }


class TestHandleLinkingFeedback:
    """Verify feedback handler acks and logs correct audit event."""

    def test_acks_immediately(self):
        """Handler calls ack() immediately (fire-and-forget)."""
        ack = Mock()
        body = _body("linking_feedback_AIPO_123_thumbs_up")

        with patch("listeners.actions.feedback_actions.audit_log"):
            handle_linking_feedback(ack=ack, body=body)

        ack.assert_called_once()

    def test_logs_thumbs_up_audit_event(self):
        """Thumbs up logs linking_feedback_thumbs_up with actor_id, resource_id, status."""
        ack = Mock()
        body = _body("linking_feedback_AIPO_123_thumbs_up", user_id="U456")

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        mock_audit.assert_called_once()
        call_kw = mock_audit.call_args.kwargs
        assert mock_audit.call_args[0][1] == "linking_feedback_thumbs_up"
        assert call_kw["actor_id"] == "U456"
        assert call_kw["resource_id"] == "AIPO-123"
        assert call_kw["status"] == "thumbs_up"

    def test_logs_thumbs_down_audit_event(self):
        """Thumbs down logs linking_feedback_thumbs_down."""
        ack = Mock()
        body = _body("linking_feedback_AIPO_456_thumbs_down")

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        mock_audit.assert_called_once()
        assert mock_audit.call_args[0][1] == "linking_feedback_thumbs_down"
        assert mock_audit.call_args.kwargs["resource_id"] == "AIPO-456"
        assert mock_audit.call_args.kwargs["status"] == "thumbs_down"

    def test_logs_not_relevant_audit_event(self):
        """Not relevant logs linking_feedback_not_relevant."""
        ack = Mock()
        body = _body("linking_feedback_AIPO_789_not_relevant")

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        mock_audit.assert_called_once()
        assert mock_audit.call_args[0][1] == "linking_feedback_not_relevant"
        assert mock_audit.call_args.kwargs["resource_id"] == "AIPO-789"
        assert mock_audit.call_args.kwargs["status"] == "not_relevant"

    def test_parses_sanitized_key_restores_hyphen(self):
        """Action ID with AIPO_123 parses to resource_id AIPO-123."""
        ack = Mock()
        body = _body("linking_feedback_AIPO_123_thumbs_up")

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        assert mock_audit.call_args.kwargs["resource_id"] == "AIPO-123"

    def test_empty_actions_returns_early_no_audit_log(self):
        """When actions array is empty, handler returns early without calling audit_log."""
        ack = Mock()
        body = {"user": {"id": "U123"}, "channel": {"id": "C1"}, "actions": []}

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        ack.assert_called_once()
        mock_audit.assert_not_called()

    def test_invalid_action_id_returns_early_no_audit_log(self):
        """When action_id does not match pattern, handler returns early without calling audit_log."""
        ack = Mock()
        body = _body("invalid_action_id_format")

        with patch("listeners.actions.feedback_actions.audit_log") as mock_audit:
            handle_linking_feedback(ack=ack, body=body)

        ack.assert_called_once()
        mock_audit.assert_not_called()
