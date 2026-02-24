"""Tests for tools/jira/client.py — JiraClient (Story 2.2, 3.3, 5.1)."""

from unittest.mock import Mock, patch

from tools.jira.client import JiraClient


class TestJiraClient:
    """Test JiraClient instantiation and create_issue reporter param."""

    def test_client_instantiates(self):
        """JiraClient can be instantiated (no credentials needed for init)."""
        with patch("tools.jira.client.JIRA_BASE_URL", "https://jira.example.com"):
            with patch("tools.jira.client.JIRA_USER_EMAIL", "bot@example.com"):
                with patch("tools.jira.client.JIRA_API_TOKEN", "token"):
                    client = JiraClient()
                    assert client.project_key == "AIPO"

    @patch("tools.jira.client.AtlassianJira")
    def test_create_issue_with_reporter_includes_reporter_in_fields(self, mock_jira_cls):
        """create_issue with reporter_account_id → fields include reporter."""
        mock_jira = Mock()
        mock_jira.create_issue.return_value = {"key": "AIPO-1"}
        mock_jira_cls.return_value = mock_jira

        client = JiraClient(url="https://x", username="u", token="t", project_key="AIPO")
        client._jira = mock_jira

        client.create_issue(
            summary="Test",
            description="Desc",
            reporter_account_id="acc-123",
            actor_id="U1",
        )

        mock_jira.create_issue.assert_called_once()
        call_args = mock_jira.create_issue.call_args
        fields = call_args.kwargs.get("fields") if call_args.kwargs else (call_args[0][0] if call_args[0] else {})
        assert isinstance(fields, dict)
        assert fields.get("reporter") == {"accountId": "acc-123"}

    @patch("tools.jira.client.AtlassianJira")
    def test_create_issue_without_reporter_omits_reporter(self, mock_jira_cls):
        """create_issue without reporter_account_id → no reporter in fields."""
        mock_jira = Mock()
        mock_jira.create_issue.return_value = {"key": "AIPO-1"}
        mock_jira_cls.return_value = mock_jira

        client = JiraClient(url="https://x", username="u", token="t", project_key="AIPO")
        client._jira = mock_jira

        client.create_issue(summary="Test", description="Desc", actor_id="U1")

        mock_jira.create_issue.assert_called_once()
        call_args = mock_jira.create_issue.call_args
        fields = call_args.kwargs.get("fields") if call_args.kwargs else (call_args[0][0] if call_args[0] else {})
        assert isinstance(fields, dict)
        assert "reporter" not in fields
