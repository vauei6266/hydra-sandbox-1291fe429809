"""Tests for listeners/commands/discovery.py — /discover command handler."""

from unittest.mock import Mock, patch

from listeners.commands.discovery import discover_command_callback


class TestDiscoverCommand:
    def setup_method(self):
        self.ack = Mock()
        self.respond = Mock()
        self.client = Mock()
        self.client.chat_postMessage.return_value = {"ts": "msg_ts_1"}
        self.command = {
            "text": "feature flags",
            "user_id": "U123",
            "channel_id": "C456",
        }

    @patch("listeners.commands.discovery.run_discovery_async")
    def test_calls_ack_immediately(self, mock_run):
        discover_command_callback(command=self.command, ack=self.ack, respond=self.respond, client=self.client)
        self.ack.assert_called_once()

    @patch("listeners.commands.discovery.run_discovery_async")
    def test_posts_searching_in_thread_and_calls_discovery(self, mock_run):
        discover_command_callback(command=self.command, ack=self.ack, respond=self.respond, client=self.client)

        self.client.chat_postMessage.assert_called_once_with(channel="C456", text="Searching…")
        mock_run.assert_called_once_with(
            query="feature flags",
            user_id="U123",
            channel_id="C456",
            thread_ts="msg_ts_1",
            client=self.client,
        )

    def test_empty_query_responds_with_usage(self):
        self.command["text"] = ""
        discover_command_callback(command=self.command, ack=self.ack, respond=self.respond, client=self.client)

        self.ack.assert_called_once()
        self.respond.assert_called_once()
        assert "Usage" in self.respond.call_args[0][0]

    def test_whitespace_query_responds_with_usage(self):
        self.command["text"] = "   "
        discover_command_callback(command=self.command, ack=self.ack, respond=self.respond, client=self.client)

        self.ack.assert_called_once()
        assert "Usage" in self.respond.call_args[0][0]

    @patch("listeners.commands.discovery.run_discovery_async")
    def test_handles_exception_gracefully(self, mock_run):
        self.client.chat_postMessage.side_effect = Exception("api error")
        discover_command_callback(command=self.command, ack=self.ack, respond=self.respond, client=self.client)
        self.ack.assert_called_once()
        self.respond.assert_called_once()
