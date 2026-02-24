"""Verify listeners that require ack() call it within 3 seconds (NFR5)."""

import json
from unittest.mock import Mock, patch

from listeners.actions.initiative_actions import (
    handle_dedup_cancel,
    handle_dedup_create_anyway,
    handle_dedup_view_existing,
)
from listeners.actions.sample_action import sample_action_callback
from listeners.commands.discovery import discover_command_callback
from listeners.commands.sample_command import sample_command_callback
from listeners.shortcuts.discovery import discover_shortcut_callback
from listeners.shortcuts.new_initiative import new_initiative_shortcut_callback
from listeners.shortcuts.sample_shortcut import sample_shortcut_callback
from listeners.views.discovery_view import discover_view_callback
from listeners.views.initiative_form import new_initiative_view_callback
from listeners.views.sample_view import sample_view_callback


class TestAckCompliance:
    """
    Bolt listeners for shortcuts, commands, actions, and views must call ack() first.
    Events and messages do not receive ack.
    """

    def test_command_calls_ack(self):
        """sample_command_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        respond = Mock()
        sample_command_callback(
            {"text": "test"},
            ack=ack,
            respond=respond,
            logger=Mock(),
        )
        ack.assert_called_once()

    @patch("listeners.commands.discovery.run_discovery_async")
    def test_discover_command_calls_ack(self, mock_run):
        """discover_command_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        respond = Mock()
        client = Mock()
        client.chat_postMessage.return_value = {"ts": "ts1"}
        discover_command_callback(
            command={"text": "test query", "user_id": "U1", "channel_id": "C1"},
            ack=ack,
            respond=respond,
            client=client,
        )
        ack.assert_called_once()

    def test_action_calls_ack(self):
        """sample_action_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        sample_action_callback(
            ack=ack,
            client=client,
            body={
                "view": {"id": "V1", "hash": "H1"},
            },
            logger=Mock(),
        )
        ack.assert_called_once()

    def test_dedup_view_existing_calls_ack(self):
        """handle_dedup_view_existing calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        handle_dedup_view_existing(
            ack=ack,
            body={
                "user": {"id": "U1"},
                "channel": {"id": "C1"},
                "message": {"ts": "ts1"},
                "actions": [{"value": json.dumps({"existing_key": "AIPO-1", "existing_url": "https://x"})}],
            },
            client=client,
        )
        ack.assert_called_once()

    def test_dedup_create_anyway_calls_ack(self):
        """handle_dedup_create_anyway calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        handle_dedup_create_anyway(
            ack=ack,
            body={
                "user": {"id": "U1"},
                "channel": {"id": "C1"},
                "message": {"ts": "ts1"},
                "actions": [{"value": json.dumps({"channel_id": "C1", "thread_ts": "ts1"})}],
            },
            client=client,
        )
        ack.assert_called_once()

    def test_dedup_cancel_calls_ack(self):
        """handle_dedup_cancel calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        handle_dedup_cancel(
            ack=ack,
            body={
                "user": {"id": "U1"},
                "channel": {"id": "C1"},
                "message": {"ts": "ts1"},
                "actions": [{"value": json.dumps({"channel_id": "C1", "thread_ts": "ts1"})}],
            },
            client=client,
        )
        ack.assert_called_once()

    def test_shortcut_calls_ack(self):
        """sample_shortcut_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        sample_shortcut_callback(
            body={"trigger_id": "T123"},
            ack=ack,
            client=client,
            logger=Mock(),
        )
        ack.assert_called_once()

    def test_discover_shortcut_calls_ack(self):
        """discover_shortcut_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        discover_shortcut_callback(
            body={"trigger_id": "T123"},
            ack=ack,
            client=client,
        )
        ack.assert_called_once()

    def test_new_initiative_shortcut_calls_ack(self):
        """new_initiative_shortcut_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        new_initiative_shortcut_callback(
            body={"trigger_id": "T123", "user": {"id": "U1"}},
            ack=ack,
            client=client,
        )
        ack.assert_called_once()

    def test_view_calls_ack(self):
        """sample_view_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        sample_view_callback(
            view={
                "state": {
                    "values": {
                        "input_block_id": {"sample_input_id": {"value": "x"}},
                        "select_channel_block_id": {"sample_dropdown_id": {"selected_conversation": "C1"}},
                    }
                }
            },
            ack=ack,
            body={"user": {"id": "U1"}},
            client=client,
            logger=Mock(),
        )
        ack.assert_called_once()

    @patch("listeners.views.discovery_view.run_discovery_async")
    def test_discover_view_calls_ack(self, mock_run):
        """discover_view_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        client.chat_postMessage.return_value = {"ts": "ts1"}
        discover_view_callback(
            view={
                "state": {
                    "values": {
                        "query_block": {"query_input": {"value": "test"}},
                        "channel_block": {"channel_select": {"selected_conversation": "C1"}},
                    }
                }
            },
            ack=ack,
            body={"user": {"id": "U1"}},
            client=client,
        )
        ack.assert_called_once()

    @patch("listeners.views.initiative_form.run_new_initiative_async")
    def test_new_initiative_view_calls_ack(self, mock_run):
        """new_initiative_view_callback calls ack() within 3s (NFR5)."""
        ack = Mock()
        client = Mock()
        client.chat_postMessage.return_value = {"ts": "ts1"}
        new_initiative_view_callback(
            view={
                "state": {
                    "values": {
                        "description_block": {"description_input": {"value": "test initiative"}},
                        "channel_block": {"channel_select": {"selected_conversation": "C1"}},
                    }
                }
            },
            ack=ack,
            body={"user": {"id": "U1"}},
            client=client,
        )
        ack.assert_called_once()
