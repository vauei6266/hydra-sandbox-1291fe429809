"""Tests for status notify queue (Story 5.7).

Mocks boto3 SQS client; asserts enqueue on failure, process and delete on success.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from tools.jira.status_notify_queue import (
    _reset_sqs_client,
    enqueue_status_event,
    process_one_message,
)


@pytest.fixture(autouse=True)
def reset_sqs_client():
    """Reset SQS client cache between tests to avoid mock pollution."""
    _reset_sqs_client()
    yield
    _reset_sqs_client()


class TestEnqueueStatusEvent:
    """Test enqueue_status_event."""

    def test_enqueue_skipped_when_queue_url_empty(self):
        """STATUS_NOTIFY_QUEUE_URL empty → no boto3 call, log 'would enqueue', returns False."""
        with patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", ""):
            with patch("tools.jira.status_notify_queue.logger") as mock_logger:
                result = enqueue_status_event(
                    {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
                )
        assert result is False
        mock_logger.info.assert_called_once()
        assert "would enqueue" in mock_logger.info.call_args[0][0]

    def test_enqueue_calls_send_message_when_queue_configured(self):
        """When queue URL set, send_message called with correct event JSON."""
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
            patch("tools.jira.status_notify_queue.audit_log") as mock_audit,
        ):
            mock_client = MagicMock()
            mock_client_factory.return_value = mock_client

            event = {"initiative_key": "AIPO-42", "new_status": "Declined", "project_key": "AIPO"}
            result = enqueue_status_event(event)

        assert result is True
        mock_client.send_message.assert_called_once()
        call_kwargs = mock_client.send_message.call_args[1]
        assert call_kwargs["QueueUrl"] == "https://sqs.us-east-1.amazonaws.com/123/queue"
        assert json.loads(call_kwargs["MessageBody"]) == event
        mock_audit.assert_called_once()
        call_kwargs_audit = mock_audit.call_args[1]
        assert call_kwargs_audit["status"] == "success"
        assert call_kwargs_audit["resource_id"] == "AIPO-42"

    def test_enqueue_audit_failed_on_sqs_error(self):
        """On SQS send_message failure, audit_log with status=failed."""
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
            patch("tools.jira.status_notify_queue.audit_log") as mock_audit,
        ):
            mock_client = MagicMock()
            mock_client.send_message.side_effect = Exception("SQS error")
            mock_client_factory.return_value = mock_client

            result = enqueue_status_event({"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"})

        assert result is False
        mock_audit.assert_called_once()
        assert mock_audit.call_args[1]["status"] == "failed"


class TestProcessOneMessage:
    """Test process_one_message (consumer)."""

    def test_process_skipped_when_queue_url_empty(self):
        """STATUS_NOTIFY_QUEUE_URL empty → no boto3 call, returns False."""
        with patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", ""):
            result = process_one_message()
        assert result is False

    def test_process_receives_and_deletes_on_success(self):
        """Receive message, run_status_notify succeeds, delete_message called."""
        event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        sqs_response = {"Messages": [{"Body": json.dumps(event), "ReceiptHandle": "handle-123"}]}
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
            patch("flows.status_notify.run_status_notify") as mock_notify,
        ):
            mock_client = MagicMock()
            mock_client.receive_message.return_value = sqs_response
            mock_client_factory.return_value = mock_client

            result = process_one_message()

        assert result is True
        mock_notify.assert_called_once_with(event)
        mock_client.delete_message.assert_called_once()
        assert mock_client.delete_message.call_args[1]["ReceiptHandle"] == "handle-123"

    def test_process_no_delete_on_run_status_notify_failure(self):
        """run_status_notify raises → do not delete; message returns after visibility timeout."""
        event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        sqs_response = {"Messages": [{"Body": json.dumps(event), "ReceiptHandle": "handle-123"}]}
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
            patch("flows.status_notify.run_status_notify") as mock_notify,
        ):
            mock_notify.side_effect = Exception("Slack API error")
            mock_client = MagicMock()
            mock_client.receive_message.return_value = sqs_response
            mock_client_factory.return_value = mock_client

            result = process_one_message()

        assert result is True
        mock_client.delete_message.assert_not_called()

    def test_process_no_messages_returns_false(self):
        """No messages in queue → returns False."""
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
        ):
            mock_client = MagicMock()
            mock_client.receive_message.return_value = {}
            mock_client_factory.return_value = mock_client

            result = process_one_message()

        assert result is False

    def test_process_invalid_event_schema_deletes_message(self):
        """Invalid event (missing initiative_key) → delete to avoid poison pill."""
        bad_event = {"new_status": "Approved", "project_key": "AIPO"}
        sqs_response = {"Messages": [{"Body": json.dumps(bad_event), "ReceiptHandle": "handle-123"}]}
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("boto3.client") as mock_client_factory,
            patch("flows.status_notify.run_status_notify") as mock_notify,
        ):
            mock_client = MagicMock()
            mock_client.receive_message.return_value = sqs_response
            mock_client_factory.return_value = mock_client

            result = process_one_message()

        assert result is True
        mock_notify.assert_not_called()
        mock_client.delete_message.assert_called_once()

    def test_process_exponential_backoff_calls_change_message_visibility(self):
        """Retry (ApproximateReceiveCount=2) → change_message_visibility with extended timeout."""
        event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        sqs_response = {
            "Messages": [
                {
                    "Body": json.dumps(event),
                    "ReceiptHandle": "handle-123",
                    "Attributes": {"ApproximateReceiveCount": "2"},
                }
            ]
        }
        with (
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue"),
            patch("tools.jira.status_notify_queue.STATUS_NOTIFY_VISIBILITY_TIMEOUT", 60),
            patch("boto3.client") as mock_client_factory,
            patch("flows.status_notify.run_status_notify"),
        ):
            mock_client = MagicMock()
            mock_client.receive_message.return_value = sqs_response
            mock_client_factory.return_value = mock_client

            result = process_one_message()

        assert result is True
        mock_client.change_message_visibility.assert_called_once()
        call_kwargs = mock_client.change_message_visibility.call_args[1]
        assert call_kwargs["VisibilityTimeout"] == 120  # 60 * 2^(2-1)
