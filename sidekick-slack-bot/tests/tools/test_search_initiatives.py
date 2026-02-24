"""Tests for tools.jira.search_initiatives - search_jira_initiatives tool."""

import pytest
from unittest.mock import MagicMock, patch

from tools.jira.search_initiatives import search_jira_initiatives, _reset_client_for_tests


@pytest.fixture(autouse=True)
def _reset_shared_client():
    """Reset shared JiraClient between tests so each test gets a fresh mock."""
    _reset_client_for_tests()
    yield


class TestSearchJiraInitiatives:
    def test_calls_jira_client_search_initiatives(self):
        with patch("tools.jira.search_initiatives.JiraClient") as MockClient:
            mock_instance = MagicMock()
            mock_instance.search_initiatives.return_value = [
                {"key": "AIPO-1", "summary": "Test", "status": "Done", "url": "https://x/browse/AIPO-1"}
            ]
            MockClient.return_value = mock_instance

            result = search_jira_initiatives("test query", actor_id="U123")

            mock_instance.search_initiatives.assert_called_once_with(query="test query", actor_id="U123")
            assert len(result) == 1
            assert result[0]["key"] == "AIPO-1"

    def test_returns_empty_list_when_client_returns_empty(self):
        with patch("tools.jira.search_initiatives.JiraClient") as MockClient:
            mock_instance = MagicMock()
            mock_instance.search_initiatives.return_value = []
            MockClient.return_value = mock_instance

            result = search_jira_initiatives("no match")

            assert result == []
