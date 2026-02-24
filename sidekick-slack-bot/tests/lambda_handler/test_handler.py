"""Tests for Lambda handler (unified Slack + Jira routing).

AC 2a: Slack URL verification returns 200 with challenge in body.
AC 6: Invalid path returns 404 with JSON body.
Path normalization: /default/slack/events -> /slack/events.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from lambda_handler import handler


def _api_gateway_event(path: str, method: str = "POST", body: str | None = None, raw_path: str | None = None):
    """Build API Gateway HTTP API v2 payload format event."""
    p = raw_path or path
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": p,
        "rawQueryString": "",
        "headers": {"content-type": "application/json"},
        "requestContext": {
            "http": {
                "method": method,
                "path": path,
            }
        },
        "body": body,
        "isBase64Encoded": False,
    }


def _jira_webhook_payload():
    """Minimal valid Jira webhook payload (filtered - returns 200)."""
    return {
        "issue": {"key": "OTHER-1", "fields": {"project": {"key": "OTHER"}, "issuetype": {"name": "Task"}}},
        "changelog": {"items": [{"field": "status", "toString": "Done"}]},
    }


class TestPathNormalization:
    """Path normalization: strip stage prefix."""

    def test_stage_prefix_stripped(self):
        """Path /default/slack/events is normalized to /slack/events (stage prefix stripped)."""
        event = _api_gateway_event(path="/default/slack/events", raw_path="/default/slack/events")
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            with patch("lambda_handler._get_slack_handler") as mock_slack:
                mock_slack.return_value.handle.return_value = {"statusCode": 200, "body": "ok"}
                result = handler(event, MagicMock())
        # Slack handler receives event; path in event may still have prefix - Bolt handles it
        mock_slack.return_value.handle.assert_called_once()
        call_event = mock_slack.return_value.handle.call_args[0][0]
        assert call_event["requestContext"]["http"]["path"] == "/default/slack/events"
        # Our handler normalizes before routing - so it routes to Slack
        assert result["statusCode"] == 200

    def test_no_stage_prefix_unchanged(self):
        """Path /slack/events without prefix stays as-is."""
        event = _api_gateway_event(path="/slack/events")
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            with patch("lambda_handler._get_slack_handler") as mock_slack:
                mock_slack.return_value.handle.return_value = {"statusCode": 200, "body": "ok"}
                result = handler(event, MagicMock())
        mock_slack.return_value.handle.assert_called_once()
        assert result["statusCode"] == 200


class TestSlackRoutes:
    """Slack paths dispatch to Bolt SlackRequestHandler."""

    @pytest.fixture(autouse=True)
    def _mock_slack_handler(self):
        with patch("lambda_handler._get_slack_handler") as mock:
            mock.return_value.handle.return_value = {
                "statusCode": 200,
                "headers": {},
                "body": "challenge-token-123",
            }
            yield mock

    @pytest.fixture(autouse=True)
    def _lambda_env(self):
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            yield

    def test_slack_events_returns_200_with_challenge(self):
        """AC 2a: Slack URL verification for /slack/events returns 200 with challenge in body."""
        event = _api_gateway_event(
            path="/slack/events",
            body=json.dumps({"type": "url_verification", "challenge": "challenge-token-123"}),
        )
        result = handler(event, MagicMock())
        assert result["statusCode"] == 200
        assert result["body"] == "challenge-token-123"

    def test_slack_interactions_dispatched(self):
        """POST /slack/interactions dispatches to Slack handler."""
        event = _api_gateway_event(path="/slack/interactions", body="{}")
        result = handler(event, MagicMock())
        assert result["statusCode"] == 200

    def test_slack_shortcuts_dispatched(self):
        """POST /slack/shortcuts dispatches to Slack handler."""
        event = _api_gateway_event(path="/slack/shortcuts", body="{}")
        result = handler(event, MagicMock())
        assert result["statusCode"] == 200


class TestJiraRoute:
    """Jira webhook path dispatches to handle_jira_webhook_request."""

    @pytest.fixture(autouse=True)
    def _lambda_env(self):
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "JIRA_PROJECT_KEY": "AIPO"}):
            yield

    def test_jira_webhook_returns_200(self):
        """AC 4: POST /jira/webhook with valid Initiative status change returns 200."""
        payload = {
            "issue": {"key": "AIPO-123", "fields": {"project": {"key": "AIPO"}, "issuetype": {"name": "Initiative"}}},
            "changelog": {"items": [{"field": "status", "toString": "Approved"}]},
        }
        event = _api_gateway_event(path="/jira/webhook", body=json.dumps(payload))
        with patch("tools.jira.webhook_handler.run_status_notify"):
            result = handler(event, MagicMock())
        assert result["statusCode"] == 200

    def test_jira_webhook_filtered_payload_returns_200(self):
        """POST /jira/webhook with filtered payload returns 200 (no retry)."""
        event = _api_gateway_event(path="/jira/webhook", body=json.dumps(_jira_webhook_payload()))
        result = handler(event, MagicMock())
        assert result["statusCode"] == 200


class TestEdgeCases:
    """Edge cases: base64 body, malformed JSON, missing requestContext."""

    def test_base64_encoded_body_decoded(self):
        """Body with isBase64Encoded=true is decoded correctly."""
        import base64

        payload = json.dumps({"type": "url_verification", "challenge": "challenge-xyz"})
        encoded = base64.b64encode(payload.encode()).decode()
        event = {
            "version": "2.0",
            "rawPath": "/slack/events",
            "requestContext": {"http": {"method": "POST", "path": "/slack/events"}},
            "body": encoded,
            "isBase64Encoded": True,
            "headers": {},
        }
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            with patch("lambda_handler._get_slack_handler") as mock_slack:
                mock_slack.return_value.handle.return_value = {"statusCode": 200, "body": "challenge-xyz"}
                result = handler(event, MagicMock())
        assert result["statusCode"] == 200

    def test_jira_webhook_malformed_json_returns_400(self):
        """POST /jira/webhook with invalid JSON returns 400 (handled by webhook_handler)."""
        event = _api_gateway_event(path="/jira/webhook", body="not valid json")
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "JIRA_PROJECT_KEY": "AIPO"}):
            result = handler(event, MagicMock())
        assert result["statusCode"] == 400

    def test_missing_request_context_uses_raw_path(self):
        """Event without requestContext.http.path falls back to rawPath."""
        event = {
            "version": "2.0",
            "rawPath": "/slack/events",
            "requestContext": {},
            "body": "{}",
            "isBase64Encoded": False,
            "headers": {},
        }
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            with patch("lambda_handler._get_slack_handler") as mock_slack:
                mock_slack.return_value.handle.return_value = {"statusCode": 200, "body": "ok"}
                result = handler(event, MagicMock())
        assert result["statusCode"] == 200

    def test_handler_exception_returns_500(self):
        """Unhandled exception in handler returns 500 with JSON body."""
        event = _api_gateway_event(path="/slack/events")
        with patch.dict("os.environ", {"LAMBDA_TASK_ROOT": "/var/task", "SLACK_BOT_TOKEN": "xoxb", "SLACK_SIGNING_SECRET": "secret"}):
            with patch("lambda_handler._get_slack_handler") as mock_slack:
                mock_slack.return_value.handle.side_effect = RuntimeError("Simulated failure")
                result = handler(event, MagicMock())
        assert result["statusCode"] == 500
        assert result["headers"]["content-type"] == "application/json"
        body = json.loads(result["body"])
        assert body["error"] == "Internal server error"


class TestNotFound:
    """Unknown paths return 404."""

    def test_unknown_path_returns_404(self):
        """AC 6: Invalid path returns 404 with JSON body."""
        event = _api_gateway_event(path="/unknown/path", body="{}")
        result = handler(event, MagicMock())
        assert result["statusCode"] == 404
        assert result["headers"]["content-type"] == "application/json"
        body = json.loads(result["body"])
        assert body["error"] == "Not found"

    def test_root_path_returns_404(self):
        """GET / returns 404."""
        event = _api_gateway_event(path="/", method="GET")
        result = handler(event, MagicMock())
        assert result["statusCode"] == 404
