"""Tests for listeners/views/discovery_view.py — discover modal submission handler."""

from unittest.mock import Mock, patch

from listeners.views.discovery_view import discover_view_callback


class TestDiscoverView:
    def setup_method(self):
        self.ack = Mock()
        self.client = Mock()
        self.client.chat_postMessage.return_value = {"ts": "msg_ts_1"}
        self.body = {"user": {"id": "U123"}}
        self.view_with_channel = {
            "state": {
                "values": {
                    "query_block": {"query_input": {"value": "feature flags tools"}},
                    "channel_block": {"channel_select": {"selected_conversation": "C456"}},
                }
            }
        }
        self.view_without_channel = {
            "state": {
                "values": {
                    "query_block": {"query_input": {"value": "feature flags tools"}},
                    "channel_block": {"channel_select": {"selected_conversation": None}},
                }
            }
        }

    @patch("listeners.views.discovery_view.run_discovery_async")
    def test_calls_ack_immediately(self, mock_run):
        discover_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)
        self.ack.assert_called_once()

    @patch("listeners.views.discovery_view.run_discovery_async")
    def test_posts_searching_and_calls_discovery(self, mock_run):
        discover_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)

        self.client.chat_postMessage.assert_called_once_with(channel="C456", text="Searching…")
        mock_run.assert_called_once_with(
            query="feature flags tools",
            user_id="U123",
            channel_id="C456",
            thread_ts="msg_ts_1",
            client=self.client,
        )

    @patch("listeners.views.discovery_view.run_discovery_async")
    def test_falls_back_to_dm_when_no_channel(self, mock_run):
        self.client.conversations_open.return_value = {"channel": {"id": "D789"}}
        discover_view_callback(view=self.view_without_channel, ack=self.ack, body=self.body, client=self.client)

        self.client.conversations_open.assert_called_once_with(users=["U123"])
        self.client.chat_postMessage.assert_called_once_with(channel="D789", text="Searching…")
        mock_run.assert_called_once()
        assert mock_run.call_args.kwargs["channel_id"] == "D789"

    def test_handles_exception_gracefully(self):
        self.client.chat_postMessage.side_effect = Exception("api error")
        discover_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)
        self.ack.assert_called_once()
