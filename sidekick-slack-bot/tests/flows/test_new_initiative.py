"""Tests for flows/new_initiative.py — New Initiative flow (Story 3.1 + 3.2)."""

from unittest.mock import Mock, patch

from flows.new_initiative import run_new_initiative, run_new_initiative_async


class TestRunNewInitiative:
    @patch("flows.new_initiative.JiraClient")
    def test_strong_match_posts_dedup_blocks(self, mock_jira_cls):
        """Story 3.2: strong match → post dedup warning blocks."""
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = [
            {"key": "AIPO-123", "summary": "Similar", "status": "Open", "url": "https://jira/browse/AIPO-123"},
        ]
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_new_initiative(
            description="Add SSO authentication flow for users",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        client.chat_postMessage.assert_called_once()
        call_kw = client.chat_postMessage.call_args.kwargs
        assert "blocks" in call_kw
        assert call_kw["channel"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
        assert "Similar initiative exists" in str(call_kw.get("text", ""))

        # Integration: blocks must follow Architecture structure (section → context → divider → actions)
        blocks = call_kw.get("blocks", [])
        types = [b.get("type", "") for b in blocks]
        assert types == ["section", "context", "divider", "actions"]

    @patch("flows.new_initiative.run_ticket_creation")
    @patch("flows.new_initiative.JiraClient")
    def test_no_match_proceeds_to_create(self, mock_jira_cls, mock_ticket_creation):
        """Story 3.3: no strong match → invoke ticket creation (extract+create)."""
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []

        mock_jira_cls.return_value = mock_jira
        client = Mock()

        run_new_initiative(
            description="Add new feature for dashboard",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_ticket_creation.assert_called_once()
        call_kw = mock_ticket_creation.call_args.kwargs
        assert call_kw["description"] == "Add new feature for dashboard"
        assert call_kw["user_id"] == "U1"
        assert call_kw["channel_id"] == "C1"
        assert call_kw["thread_ts"] == "ts1"
        assert call_kw["client"] is client
        assert call_kw["dedup_results"] == []

    @patch("flows.new_initiative.run_ticket_creation")
    @patch("flows.new_initiative.JiraClient")
    def test_short_description_no_strong_match(self, mock_jira_cls, mock_ticket_creation):
        """Description < DEDUP_MIN_QUERY_LENGTH → no strong match; invoke creation with dedup_results."""
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = [
            {"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"},
        ]
        mock_jira_cls.return_value = mock_jira
        client = Mock()

        run_new_initiative(
            description="short",  # 5 chars < 10
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_ticket_creation.assert_called_once()
        assert mock_ticket_creation.call_args.kwargs["dedup_results"] == [
            {"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"},
        ]

    def test_skips_when_no_client(self):
        """No client → skip flow, no post."""
        with patch("flows.new_initiative.audit_log") as mock_audit:
            run_new_initiative(
                description="test",
                user_id="U1",
                channel_id="C1",
                thread_ts="ts1",
                client=None,
            )
        mock_audit.assert_called()
        assert mock_audit.call_args.kwargs.get("status") == "skipped"

    @patch("flows.new_initiative.JiraClient")
    def test_posts_error_fallback_when_exception_raised(self, mock_jira_cls):
        """Flow should post fallback if Jira/search raises."""
        mock_jira = Mock()
        mock_jira.search_initiatives.side_effect = Exception("API error")
        mock_jira_cls.return_value = mock_jira
        client = Mock()

        run_new_initiative(
            description="test initiative",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Sorry, something went wrong. Please try again.",
        )


class TestRunNewInitiativeAsync:
    def test_runs_in_background_thread(self):
        client = Mock()
        with patch("flows.new_initiative.audit_log"):
            t = run_new_initiative_async(
                description="test",
                user_id="U1",
                channel_id="C1",
                thread_ts=None,
                client=client,
            )
            t.join(timeout=5)

        assert not t.is_alive()
