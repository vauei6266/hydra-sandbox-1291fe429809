"""Tests for flows/discovery.py — discovery flow with Jira and Confluence search integration."""

from unittest.mock import Mock, patch

from flows.discovery import run_discovery, run_discovery_async


class TestRunDiscovery:
    def test_posts_jira_and_confluence_results_via_client(self):
        """Discovery posts blocks (not plain text) with expected structure and fallback."""
        client = Mock()
        initiatives = [
            {"key": "AIPO-1", "summary": "Feature X", "status": "Done", "url": "https://x/browse/AIPO-1"},
            {"key": "AIPO-2", "summary": "Feature Y", "status": "In Progress", "url": "https://x/browse/AIPO-2"},
        ]
        kb_pages = [
            {"title": "KB Doc", "url": "https://x/wiki/doc", "excerpt": "Relevant excerpt"},
        ]
        with patch("flows.discovery.search_jira_initiatives", return_value=initiatives):
            with patch("flows.discovery.search_confluence_kb", return_value=kb_pages):
                run_discovery(query="feature flags", user_id="U1", channel_id="C1", thread_ts="ts1", client=client)

        client.chat_postMessage.assert_called_once()
        call_kwargs = client.chat_postMessage.call_args.kwargs
        assert call_kwargs["channel"] == "C1"
        assert call_kwargs["thread_ts"] == "ts1"
        assert "blocks" in call_kwargs
        blocks = call_kwargs["blocks"]
        assert len(blocks) > 0
        block_types = {b.get("type") for b in blocks}
        assert "section" in block_types
        assert "actions" in block_types
        # Verify "View AIPO-X" buttons and content
        all_text = str(blocks)
        assert "View AIPO-1" in all_text or "AIPO-1" in all_text
        assert "Feature X" in all_text
        assert "KB Doc" in all_text
        # Fallback text required for notifications
        assert "text" in call_kwargs
        assert len(call_kwargs["text"]) > 0

    def test_posts_empty_message_when_no_results(self):
        client = Mock()
        with patch("flows.discovery.search_jira_initiatives", return_value=[]):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                run_discovery(query="nonexistent", user_id="U1", channel_id="C1", thread_ts="ts1", client=client)

        client.chat_postMessage.assert_called_once()
        call_kwargs = client.chat_postMessage.call_args.kwargs
        assert call_kwargs["channel"] == "C1"
        assert call_kwargs["thread_ts"] == "ts1"
        assert "blocks" in call_kwargs
        assert "No known solution" in call_kwargs["text"] or "no matching" in call_kwargs["text"].lower()

    def test_posts_error_fallback_when_jira_search_raises(self):
        client = Mock()
        with patch("flows.discovery.search_jira_initiatives", side_effect=Exception("Jira API error")):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                run_discovery(query="test", user_id="U1", channel_id="C1", thread_ts="ts1", client=client)

        client.chat_postMessage.assert_called_once_with(
            channel="C1",
            thread_ts="ts1",
            text="Search failed — please try again",
        )

    def test_posts_jira_only_when_confluence_fails(self):
        """Confluence error degrades gracefully — post Jira results only."""
        client = Mock()
        initiatives = [{"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"}]
        with patch("flows.discovery.search_jira_initiatives", return_value=initiatives):
            with patch("flows.discovery.search_confluence_kb", side_effect=Exception("Confluence API error")):
                run_discovery(query="test", user_id="U1", channel_id="C1", thread_ts="ts1", client=client)

        client.chat_postMessage.assert_called_once()
        call_kwargs = client.chat_postMessage.call_args.kwargs
        assert "blocks" in call_kwargs
        assert "AIPO-1" in str(call_kwargs["blocks"]) or "AIPO-1" in call_kwargs["text"]

    def test_posts_via_say_when_no_client(self):
        say = Mock()
        with patch(
            "flows.discovery.search_jira_initiatives",
            return_value=[{"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"}],
        ):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                run_discovery(query="q", user_id="U1", channel_id="", thread_ts="ts1", say=say)

        say.assert_called_once()
        assert "blocks" in say.call_args.kwargs
        assert "AIPO-1" in str(say.call_args.kwargs["blocks"]) or "AIPO-1" in say.call_args.kwargs.get("text", "")

    def test_prefers_client_over_say(self):
        client = Mock()
        say = Mock()
        with patch("flows.discovery.search_jira_initiatives", return_value=[]):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                run_discovery(query="q", user_id="U1", channel_id="C1", thread_ts=None, say=say, client=client)

        client.chat_postMessage.assert_called_once()
        say.assert_not_called()

    def test_audit_log_called_on_success(self):
        client = Mock()
        with patch("flows.discovery.search_jira_initiatives", return_value=[]):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                with patch("flows.discovery.audit_log") as mock_audit:
                    run_discovery(query="test", user_id="U1", channel_id="C1", thread_ts=None, client=client)

                    assert mock_audit.call_count >= 2
                    started_call = mock_audit.call_args_list[0]
                    assert started_call.kwargs["status"] == "started"
                    assert started_call.args[1] == "search"
                    # slack_send and search completed both logged
                    actions = [c.args[1] for c in mock_audit.call_args_list]
                    assert "slack_send" in actions
                    assert any(c.kwargs.get("status") == "completed" for c in mock_audit.call_args_list[1:])

    def test_run_discovery_integration_blocks_contain_labels_when_ranker_returns_labeled(self):
        """When rank_discovery_results returns labeled results, blocks contain label text."""
        client = Mock()
        initiatives = [
            {"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x", "label": "existing_solution"},
        ]
        kb_pages = []
        with patch("flows.discovery.search_jira_initiatives", return_value=initiatives):
            with patch("flows.discovery.search_confluence_kb", return_value=kb_pages):
                with patch("flows.discovery.rank_discovery_results", return_value=(initiatives, kb_pages)):
                    run_discovery(query="test", user_id="U1", channel_id="C1", thread_ts="ts1", client=client)

        call_kwargs = client.chat_postMessage.call_args.kwargs
        blocks_text = str(call_kwargs.get("blocks", []))
        assert "Existing solution" in blocks_text


class TestRunDiscoveryAsync:
    def test_runs_in_background_thread(self):
        client = Mock()
        with patch("flows.discovery.search_jira_initiatives", return_value=[]):
            with patch("flows.discovery.search_confluence_kb", return_value=[]):
                t = run_discovery_async(query="q", user_id="U1", channel_id="C1", thread_ts=None, client=client)
                t.join(timeout=5)

        assert not t.is_alive()
        client.chat_postMessage.assert_called_once()
