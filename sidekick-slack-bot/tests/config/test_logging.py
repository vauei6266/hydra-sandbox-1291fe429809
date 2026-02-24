"""Tests for config.logging - structured JSON and audit schema."""

import json
import logging
from io import StringIO
from unittest.mock import patch

import pytest

from config.logging import (
    configure_logging,
    get_logger,
    audit_log,
    SERVICE_NAME,
)


class TestStructuredLogging:
    """Verify JSON output format and standard keys (level, location, message, timestamp, service)."""

    def setup_method(self):
        """Capture stdout for log inspection."""
        self._stream = StringIO()
        self._handler = logging.StreamHandler(self._stream)
        self._original_handlers = None

    def _configure_and_capture(self):
        """Configure logging to write to our stream."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")

    def _get_log_lines(self):
        """Get parsed JSON log lines from captured output."""
        self._stream.seek(0)
        lines = [ln for ln in self._stream.read().strip().split("\n") if ln.strip()]
        return [json.loads(ln) for ln in lines]

    def test_structured_log_has_standard_keys(self):
        """Log output is JSON with level, location, message, timestamp, service."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("test.module")
            log.info("test message", extra_field="value")

        lines = self._get_log_lines()
        assert len(lines) >= 1
        entry = lines[-1]
        assert entry["level"] == "info"
        assert "location" in entry, "Required key 'location' missing from log output"
        assert entry["message"] == "test message", "Required key 'message' must contain the log text"
        assert "timestamp" in entry
        assert entry["service"] == SERVICE_NAME

    def test_audit_log_has_audit_keys(self):
        """Audit helper adds action, actor_id, resource_id, status."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("audit.test")
            audit_log(log, "search", actor_id="U123", resource_id="R456", status="ok")

        lines = self._get_log_lines()
        assert len(lines) >= 1
        entry = lines[-1]
        assert entry["action"] == "search"
        assert entry["actor_id"] == "U123"
        assert entry["resource_id"] == "R456"
        assert entry["status"] == "ok"

    def test_audit_action_types(self):
        """Audit supports action types: ticket_create, slack_send, search, nl_extraction, error, linking_feedback_*."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("audit.types")
            for action in [
                "ticket_create",
                "slack_send",
                "search",
                "nl_extraction",
                "error",
                "linking_feedback_thumbs_up",
                "linking_feedback_thumbs_down",
                "linking_feedback_not_relevant",
            ]:
                audit_log(log, action, status="ok")  # type: ignore[arg-type]

        lines = self._get_log_lines()
        actions = {e["action"] for e in lines}
        assert "linking_feedback_thumbs_up" in actions
        assert "linking_feedback_thumbs_down" in actions
        assert "linking_feedback_not_relevant" in actions

    def test_audit_error_action_logs_at_error_level(self):
        """Audit action 'error' should emit at ERROR level, not INFO."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("audit.error")
            audit_log(log, "error", status="failed", message="something broke")

        lines = self._get_log_lines()
        assert len(lines) >= 1
        entry = lines[-1]
        assert entry["level"] == "error"
        assert entry["action"] == "error"

    def test_audit_invalid_action_raises(self):
        """audit_log rejects invalid action types at runtime."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("audit.invalid")
            with pytest.raises(ValueError, match="Invalid audit action"):
                audit_log(log, "delete_everything", status="ok")  # type: ignore[arg-type]

    def test_no_duplicate_event_key(self):
        """JSON output should have 'message' but not a redundant 'event' key."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("dedup.test")
            log.info("hello world")

        lines = self._get_log_lines()
        assert len(lines) >= 1
        entry = lines[-1]
        assert entry["message"] == "hello world"
        assert "event" not in entry, "Duplicate 'event' key should be removed in favor of 'message'"

    def test_json_output_per_line(self):
        """Each log line is valid JSON (CloudWatch compatible)."""
        with patch("sys.stdout", self._stream):
            configure_logging("DEBUG")
            log = get_logger("json.test")
            log.info("line1")
            log.warning("line2", code=42)

        content = self._stream.getvalue()
        for line in content.strip().split("\n"):
            if line.strip():
                parsed = json.loads(line)
                assert isinstance(parsed, dict)
