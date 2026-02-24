"""Tests for Jira webhook handler (Story 4.1).

Mocks POST with Jira payload; asserts filtering (AIPO, Approved/Declined), parsing.
"""

from starlette.testclient import TestClient

from tools.jira.webhook_handler import handle_jira_webhook_request, parse_jira_webhook


def _get_test_app():
    from starlette.applications import Starlette
    from starlette.routing import Route

    return Starlette(
        routes=[
            Route("/jira/webhook", handle_jira_webhook_request, methods=["POST"]),
        ]
    )


# Sample Jira webhook payload (Issue Updated event)
# Ref: https://developer.atlassian.com/cloud/jira/platform/webhooks/
def _make_payload(
    *,
    issue_key: str = "AIPO-123",
    project_key: str = "AIPO",
    issuetype: str = "Initiative",
    from_status: str = "In Progress",
    to_status: str = "Approved",
) -> dict:
    return {
        "issue": {
            "key": issue_key,
            "fields": {
                "project": {"key": project_key},
                "issuetype": {"name": issuetype},
            },
        },
        "changelog": {
            "items": [
                {
                    "field": "status",
                    "fromString": from_status,
                    "toString": to_status,
                }
            ]
        },
        "user": {"displayName": "Test User"},
        "timestamp": "2026-02-19T10:00:00.000Z",
    }


class TestParseJiraWebhook:
    """Test webhook payload parsing and filtering."""

    def test_approved_status_returns_event(self):
        """AIPO Initiative status change to Approved is processed."""
        payload = _make_payload(to_status="Approved")
        result = parse_jira_webhook(payload)
        assert result is not None
        assert result["initiative_key"] == "AIPO-123"
        assert result["new_status"] == "Approved"
        assert result["project_key"] == "AIPO"

    def test_declined_status_returns_event(self):
        """AIPO Initiative status change to Declined is processed."""
        payload = _make_payload(to_status="Declined")
        result = parse_jira_webhook(payload)
        assert result is not None
        assert result["new_status"] == "Declined"

    def test_non_aipo_project_filtered_out(self):
        """Non-AIPO project is filtered out."""
        payload = _make_payload(project_key="OTHER", issue_key="OTHER-1")
        result = parse_jira_webhook(payload)
        assert result is None

    def test_non_initiative_issuetype_filtered_out(self):
        """Non-Initiative issuetype is filtered out."""
        payload = _make_payload(issuetype="Task", to_status="Approved")
        result = parse_jira_webhook(payload)
        assert result is None

    def test_backlog_status_returns_event(self):
        """AIPO Initiative status change to Backlog is processed (Story 4.4)."""
        payload = _make_payload(to_status="Backlog")
        result = parse_jira_webhook(payload)
        assert result is not None
        assert result["initiative_key"] == "AIPO-123"
        assert result["new_status"] == "Backlog"

    def test_in_progress_status_returns_event(self):
        """AIPO Initiative status change to In Progress is processed (Story 4.4)."""
        payload = _make_payload(to_status="In Progress")
        result = parse_jira_webhook(payload)
        assert result is not None
        assert result["new_status"] == "In Progress"

    def test_any_status_returns_event(self):
        """Any non-empty status is accepted (Story 4.4 - no hardcoded list)."""
        payload = _make_payload(to_status="Blocked")
        result = parse_jira_webhook(payload)
        assert result is not None
        assert result["new_status"] == "Blocked"

    def test_empty_payload_returns_none(self):
        """Empty or invalid payload returns None."""
        assert parse_jira_webhook({}) is None
        assert parse_jira_webhook(None) is None

    def test_missing_changelog_returns_none(self):
        """Payload without status changelog returns None."""
        payload = {
            "issue": {"key": "AIPO-1", "fields": {"project": {"key": "AIPO"}, "issuetype": {"name": "Initiative"}}},
            "changelog": {"items": []},
        }
        result = parse_jira_webhook(payload)
        assert result is None

    def test_changelog_with_non_status_field_returns_none(self):
        """Changelog with only non-status fields returns None."""
        payload = _make_payload(to_status="Approved")
        payload["changelog"]["items"] = [{"field": "summary", "fromString": "A", "toString": "B"}]
        result = parse_jira_webhook(payload)
        assert result is None


class TestHandleJiraWebhookRequest:
    """Test HTTP endpoint with mocked POST."""

    def test_post_valid_approved_payload_returns_200(self):
        """POST with valid AIPO Initiative Approved payload returns 200."""
        payload = _make_payload(to_status="Approved")
        with TestClient(_get_test_app()) as client:
            resp = client.post("/jira/webhook", json=payload)
        assert resp.status_code == 200

    def test_post_valid_declined_payload_returns_200(self):
        """POST with valid AIPO Initiative Declined payload returns 200."""
        payload = _make_payload(to_status="Declined")
        with TestClient(_get_test_app()) as client:
            resp = client.post("/jira/webhook", json=payload)
        assert resp.status_code == 200

    def test_post_valid_in_progress_payload_invokes_status_notify(self):
        """POST with In Progress status invokes run_status_notify (Story 4.4)."""
        from unittest.mock import patch

        with patch("tools.jira.webhook_handler.run_status_notify") as mock_notify:
            payload = _make_payload(to_status="In Progress")
            with TestClient(_get_test_app()) as client:
                resp = client.post("/jira/webhook", json=payload)
            assert resp.status_code == 200
            mock_notify.assert_called_once()
            call_args = mock_notify.call_args[0][0]
            assert call_args["initiative_key"] == "AIPO-123"
            assert call_args["new_status"] == "In Progress"

    def test_post_filtered_payload_returns_200(self):
        """POST with filtered (non-AIPO) payload returns 200 (no retry)."""
        payload = _make_payload(project_key="OTHER", to_status="Approved")
        with TestClient(_get_test_app()) as client:
            resp = client.post("/jira/webhook", json=payload)
        assert resp.status_code == 200

    def test_post_invalid_json_returns_400(self):
        """POST with invalid JSON returns 400."""
        with TestClient(_get_test_app()) as client:
            resp = client.post("/jira/webhook", content=b"not json")
        assert resp.status_code == 400

    def test_get_returns_405(self):
        """GET returns 405 Method Not Allowed."""
        with TestClient(_get_test_app()) as client:
            resp = client.get("/jira/webhook")
        assert resp.status_code == 405

    def test_post_returns_200_when_status_notify_raises(self):
        """POST returns 200 even when status_notify fails; enqueues for retry (Story 5.7)."""
        from unittest.mock import patch

        with (
            patch("tools.jira.webhook_handler.run_status_notify") as mock_notify,
            patch("tools.jira.webhook_handler.enqueue_status_event") as mock_enqueue,
        ):
            mock_notify.side_effect = Exception("All retries failed")
            payload = _make_payload(to_status="Approved")
            with TestClient(_get_test_app()) as client:
                resp = client.post("/jira/webhook", json=payload)
        assert resp.status_code == 200
        mock_notify.assert_called_once()
        mock_enqueue.assert_called_once()
        enqueue_event = mock_enqueue.call_args[0][0]
        assert enqueue_event["initiative_key"] == "AIPO-123"
        assert enqueue_event["new_status"] == "Approved"
