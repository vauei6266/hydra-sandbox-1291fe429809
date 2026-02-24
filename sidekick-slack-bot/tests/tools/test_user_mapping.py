"""Tests for tools/user_mapping.py — Slack→Jira reporter mapping (Story 5.1)."""

from unittest.mock import Mock, patch

from tools.user_mapping import resolve_slack_user_to_jira_account_id


class TestResolveSlackUserToJiraAccountId:
    """Test Slack user_id → Jira accountId resolution."""

    def test_returns_none_when_no_slack_client(self):
        """No slack_client → return None."""
        assert resolve_slack_user_to_jira_account_id(None, "U123") is None

    def test_returns_none_when_no_user_id(self):
        """No user_id → return None."""
        assert resolve_slack_user_to_jira_account_id(Mock(), "") is None

    @patch("tools.user_mapping.JiraClient")
    def test_returns_account_id_when_mapping_succeeds(self, mock_jira_cls):
        """Slack users.info + Jira user search success → return accountId."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {"email": "dev@example.com"}}}
        mock_jira = Mock()
        mock_jira.user_find_by_user_string.return_value = [{"accountId": "abc123"}]
        mock_jira_cls.return_value = mock_jira

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=mock_jira)

        assert result == "abc123"
        slack.users_info.assert_called_once_with(user="U123")
        mock_jira.user_find_by_user_string.assert_called_once_with(query="dev@example.com")

    @patch("tools.user_mapping.JiraClient")
    def test_returns_none_when_no_email_in_slack_profile(self, mock_jira_cls):
        """Slack user has no email → return None."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {}}}

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=Mock())

        assert result is None

    @patch("tools.user_mapping.JiraClient")
    def test_returns_none_when_jira_user_not_found(self, mock_jira_cls):
        """Jira user search returns empty → return None."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {"email": "dev@example.com"}}}
        mock_jira = Mock()
        mock_jira.user_find_by_user_string.return_value = []

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=mock_jira)

        assert result is None

    @patch("tools.user_mapping.JiraClient")
    def test_returns_none_when_users_info_fails(self, mock_jira_cls):
        """Slack users.info fails → return None."""
        slack = Mock()
        slack.users_info.side_effect = Exception("Slack API error")

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=Mock())

        assert result is None

    @patch("tools.user_mapping.audit_log")
    @patch("tools.user_mapping.JiraClient")
    def test_returns_none_when_jira_returns_error_string(self, mock_jira_cls, mock_audit):
        """Jira user_find_by_user_string returns error string → return None, audit_log called."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {"email": "dev@example.com"}}}
        mock_jira = Mock()
        mock_jira.user_find_by_user_string.return_value = "User not found"  # atlassian can return str on error

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=mock_jira)

        assert result is None
        mock_audit.assert_called_once()
        call_kw = mock_audit.call_args.kwargs
        assert call_kw.get("status") == "reporter_mapping_failed"

    @patch("tools.user_mapping.audit_log")
    @patch("tools.user_mapping.JiraClient")
    def test_returns_none_when_jira_user_has_no_account_id(self, mock_jira_cls, mock_audit):
        """Jira returns user dict without accountId → return None, audit_log called."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {"email": "dev@example.com"}}}
        mock_jira = Mock()
        mock_jira.user_find_by_user_string.return_value = [{"displayName": "Dev", "emailAddress": "dev@example.com"}]

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=mock_jira)

        assert result is None
        mock_audit.assert_called_once()
        call_kw = mock_audit.call_args.kwargs
        assert call_kw.get("status") == "reporter_mapping_failed"
        assert "no accountId" in (call_kw.get("message") or "")

    @patch("tools.user_mapping.audit_log")
    @patch("tools.user_mapping.JiraClient")
    def test_audit_log_called_on_no_email_failure(self, mock_jira_cls, mock_audit):
        """When Slack user has no email, audit_log called with reporter_mapping_failed (AC#3)."""
        slack = Mock()
        slack.users_info.return_value = {"ok": True, "user": {"profile": {}}}

        result = resolve_slack_user_to_jira_account_id(slack, "U123", jira_client=Mock())

        assert result is None
        mock_audit.assert_called_once()
        call_kw = mock_audit.call_args.kwargs
        assert call_kw.get("status") == "reporter_mapping_failed"
