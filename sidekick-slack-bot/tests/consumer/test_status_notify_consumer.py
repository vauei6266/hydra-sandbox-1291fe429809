"""Tests for status notify consumer Lambda handler (Story 5.7)."""

import json
from unittest.mock import patch

from consumer.status_notify_consumer import lambda_handler


class TestLambdaHandler:
    """Test lambda_handler for SQS event source."""

    def test_lambda_processes_valid_records(self):
        """Valid records: run_status_notify called, processed count correct."""
        event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        records = [
            {"body": json.dumps(event), "messageId": "msg-1"},
            {"body": json.dumps({**event, "initiative_key": "AIPO-2"}), "messageId": "msg-2"},
        ]
        sqs_event = {"Records": records}

        with patch("consumer.status_notify_consumer.run_status_notify") as mock_notify:
            result = lambda_handler(sqs_event, None)

        assert result == {"statusCode": 200, "processed": 2}
        assert mock_notify.call_count == 2

    def test_lambda_skips_invalid_json_logs_and_excludes_from_processed(self):
        """Invalid JSON: log warning, skip record, processed count excludes it."""
        valid_event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        records = [
            {"body": "not valid json", "messageId": "msg-1"},
            {"body": json.dumps(valid_event), "messageId": "msg-2"},
        ]
        sqs_event = {"Records": records}

        with (
            patch("consumer.status_notify_consumer.run_status_notify") as mock_notify,
            patch("consumer.status_notify_consumer.logger") as mock_logger,
        ):
            result = lambda_handler(sqs_event, None)

        assert result == {"statusCode": 200, "processed": 1}
        mock_notify.assert_called_once()
        mock_logger.warning.assert_called()
        assert "invalid JSON" in mock_logger.warning.call_args[0][0]

    def test_lambda_skips_invalid_event_schema(self):
        """Invalid event schema (missing initiative_key): skip, exclude from processed."""
        records = [
            {"body": json.dumps({"new_status": "Approved", "project_key": "AIPO"}), "messageId": "msg-1"},
        ]
        sqs_event = {"Records": records}

        with (
            patch("consumer.status_notify_consumer.run_status_notify") as mock_notify,
            patch("consumer.status_notify_consumer.logger") as mock_logger,
        ):
            result = lambda_handler(sqs_event, None)

        assert result == {"statusCode": 200, "processed": 0}
        mock_notify.assert_not_called()
        mock_logger.warning.assert_called()
        assert "invalid event schema" in mock_logger.warning.call_args[0][0]

    def test_lambda_raises_on_run_status_notify_failure(self):
        """run_status_notify raises → re-raise (Lambda retries, does not delete)."""
        event = {"initiative_key": "AIPO-1", "new_status": "Approved", "project_key": "AIPO"}
        sqs_event = {"Records": [{"body": json.dumps(event), "messageId": "msg-1"}]}

        with patch("consumer.status_notify_consumer.run_status_notify") as mock_notify:
            mock_notify.side_effect = Exception("Slack API error")
            try:
                lambda_handler(sqs_event, None)
                assert False, "Expected exception"
            except Exception as e:
                assert "Slack API error" in str(e)

    def test_lambda_empty_records_returns_zero_processed(self):
        """Empty Records → processed 0."""
        result = lambda_handler({"Records": []}, None)
        assert result == {"statusCode": 200, "processed": 0}
