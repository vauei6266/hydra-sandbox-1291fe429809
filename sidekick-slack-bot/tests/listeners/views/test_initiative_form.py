"""Tests for listeners/views/initiative_form.py — New Initiative modal submission handler."""

from unittest.mock import Mock, patch

from listeners.views.initiative_form import new_initiative_view_callback


class TestNewInitiativeView:
    def setup_method(self):
        self.ack = Mock()
        self.client = Mock()
        self.client.chat_postMessage.return_value = {"ts": "msg_ts_1"}
        self.body = {"user": {"id": "U123"}}
        self.view_with_channel = {
            "state": {
                "values": {
                    "description_block": {"description_input": {"value": "I need a feature flags tool"}},
                    "channel_block": {"channel_select": {"selected_conversation": "C456"}},
                }
            }
        }
        self.view_without_channel = {
            "state": {
                "values": {
                    "description_block": {"description_input": {"value": "I need a feature flags tool"}},
                    "channel_block": {"channel_select": {"selected_conversation": None}},
                }
            }
        }

    @patch("listeners.views.initiative_form.run_new_initiative_async")
    def test_calls_ack_immediately(self, mock_run):
        new_initiative_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)
        self.ack.assert_called_once()

    @patch("listeners.views.initiative_form.run_new_initiative_async")
    def test_posts_analyzing_and_calls_flow(self, mock_run):
        new_initiative_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)

        self.client.chat_postMessage.assert_called_once_with(
            channel="C456",
            text="Analyzing… Checking for similar initiatives…",
        )
        mock_run.assert_called_once_with(
            description="I need a feature flags tool",
            user_id="U123",
            channel_id="C456",
            thread_ts="msg_ts_1",
            client=self.client,
        )

    @patch("listeners.views.initiative_form.run_new_initiative_async")
    def test_falls_back_to_dm_when_no_channel(self, mock_run):
        self.client.conversations_open.return_value = {"channel": {"id": "D789"}}
        new_initiative_view_callback(view=self.view_without_channel, ack=self.ack, body=self.body, client=self.client)

        self.client.conversations_open.assert_called_once_with(users=["U123"])
        self.client.chat_postMessage.assert_called_once_with(
            channel="D789",
            text="Analyzing… Checking for similar initiatives…",
        )
        mock_run.assert_called_once()
        assert mock_run.call_args.kwargs["channel_id"] == "D789"

    def test_validates_empty_description(self):
        """Empty or whitespace-only description should show validation error, not proceed."""
        view_empty = {
            "state": {
                "values": {
                    "description_block": {"description_input": {"value": ""}},
                    "channel_block": {"channel_select": {"selected_conversation": "C456"}},
                }
            }
        }
        view_whitespace = {
            "state": {
                "values": {
                    "description_block": {"description_input": {"value": "   \n  "}},
                    "channel_block": {"channel_select": {"selected_conversation": "C456"}},
                }
            }
        }
        for view in (view_empty, view_whitespace):
            new_initiative_view_callback(view=view, ack=self.ack, body=self.body, client=self.client)
            self.ack.assert_called_once_with(
                response_action="errors",
                errors={"description_block": "Please provide a description."},
            )
            self.client.chat_postMessage.assert_not_called()
            self.ack.reset_mock()
            self.client.reset_mock()

    def test_handles_exception_gracefully(self):
        self.client.chat_postMessage.side_effect = Exception("api error")
        new_initiative_view_callback(view=self.view_with_channel, ack=self.ack, body=self.body, client=self.client)
        self.ack.assert_called_once()
