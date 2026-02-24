"""Tests for listeners/shortcuts/new_initiative.py — New Initiative shortcut handler."""

from unittest.mock import Mock

from listeners.shortcuts.new_initiative import new_initiative_shortcut_callback


class TestNewInitiativeShortcut:
    def setup_method(self):
        self.ack = Mock()
        self.client = Mock()
        self.body = {"trigger_id": "T123", "user": {"id": "U1"}}

    def test_calls_ack_immediately(self):
        new_initiative_shortcut_callback(body=self.body, ack=self.ack, client=self.client)
        self.ack.assert_called_once()

    def test_opens_modal_with_description_input(self):
        new_initiative_shortcut_callback(body=self.body, ack=self.ack, client=self.client)

        self.client.views_open.assert_called_once()
        call_kwargs = self.client.views_open.call_args.kwargs
        assert call_kwargs["trigger_id"] == "T123"

        view = call_kwargs["view"]
        assert view["type"] == "modal"
        assert view["callback_id"] == "new_initiative_view"
        assert view["title"]["text"] == "New Initiative"
        assert view["submit"]["text"] == "Submit"

        blocks = view["blocks"]
        assert len(blocks) >= 2
        assert blocks[0]["block_id"] == "description_block"
        assert blocks[0]["element"]["type"] == "plain_text_input"
        assert blocks[0]["element"]["multiline"] is True
        assert "Describe your initiative" in blocks[0]["label"]["text"]
        assert blocks[1]["block_id"] == "channel_block"
        assert blocks[1]["element"]["type"] == "conversations_select"

    def test_handles_exception_gracefully(self):
        self.client.views_open.side_effect = Exception("api error")
        new_initiative_shortcut_callback(body=self.body, ack=self.ack, client=self.client)
        self.ack.assert_called_once()
