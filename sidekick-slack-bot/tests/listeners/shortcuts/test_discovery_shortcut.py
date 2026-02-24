"""Tests for listeners/shortcuts/discovery.py — discover shortcut handler."""

from unittest.mock import Mock

from listeners.shortcuts.discovery import discover_shortcut_callback


class TestDiscoverShortcut:
    def setup_method(self):
        self.ack = Mock()
        self.client = Mock()
        self.body = {"trigger_id": "T123"}

    def test_calls_ack_immediately(self):
        discover_shortcut_callback(body=self.body, ack=self.ack, client=self.client)
        self.ack.assert_called_once()

    def test_opens_modal_with_query_input(self):
        discover_shortcut_callback(body=self.body, ack=self.ack, client=self.client)

        self.client.views_open.assert_called_once()
        call_kwargs = self.client.views_open.call_args.kwargs
        assert call_kwargs["trigger_id"] == "T123"

        view = call_kwargs["view"]
        assert view["type"] == "modal"
        assert view["callback_id"] == "discover_view"

        blocks = view["blocks"]
        assert len(blocks) == 2
        assert blocks[0]["block_id"] == "query_block"
        assert blocks[0]["element"]["type"] == "plain_text_input"
        assert blocks[1]["block_id"] == "channel_block"
        assert blocks[1]["element"]["type"] == "conversations_select"

    def test_handles_exception_gracefully(self):
        self.client.views_open.side_effect = Exception("api error")
        discover_shortcut_callback(body=self.body, ack=self.ack, client=self.client)
        self.ack.assert_called_once()
