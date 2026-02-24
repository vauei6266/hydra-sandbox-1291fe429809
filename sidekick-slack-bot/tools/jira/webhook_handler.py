"""Jira webhook HTTP handler (Story 4.1).

Receives Jira Cloud webhooks (Issue Updated), validates payload,
filters for AIPO Initiative status changes, and parses event data for status_notify flow.
Approved/Declined -> approval/rejection flow; any other status -> generic status (Story 4.4).

Security: Jira Cloud webhooks do not provide signature validation out of the box.
We rely on project/issuetype/status filtering. For production, consider IP allowlist
or a shared secret in query params if your Jira supports it.
"""

import asyncio
import json

from starlette.requests import Request
from starlette.responses import Response

from config.logging import get_logger
from config.settings import JIRA_PROJECT_KEY
from flows.status_notify import run_status_notify
from tools.jira.status_notify_queue import enqueue_status_event

logger = get_logger(__name__)

INITIATIVE_ISSUETYPE = "Initiative"


def parse_jira_webhook(payload: dict | None) -> dict | None:
    """Parse and validate Jira webhook payload. Returns event dict or None if filtered.

    Filters:
    - Project must be AIPO (from config)
    - Issuetype must be Initiative
    - New status must be non-empty (from changelog toString; any status accepted per Story 4.4)
    """
    if not payload or not isinstance(payload, dict):
        return None

    issue = payload.get("issue")
    if not issue or not isinstance(issue, dict):
        return None

    fields = issue.get("fields") or {}
    if not isinstance(fields, dict):
        return None

    project_obj = fields.get("project")
    project_key = (project_obj.get("key", "") if isinstance(project_obj, dict) else "") or ""
    if project_key != JIRA_PROJECT_KEY:
        logger.debug("Webhook filtered: project %s != %s", project_key, JIRA_PROJECT_KEY)
        return None

    issuetype_obj = fields.get("issuetype")
    issuetype_name = issuetype_obj.get("name", "") if isinstance(issuetype_obj, dict) else ""
    if issuetype_name != INITIATIVE_ISSUETYPE:
        logger.debug("Webhook filtered: issuetype %s != Initiative", issuetype_name)
        return None

    changelog = payload.get("changelog") or {}
    items = changelog.get("items") or []
    new_status = None
    for item in items:
        if isinstance(item, dict) and item.get("field") == "status":
            new_status = item.get("toString", "").strip()
            break

    if not new_status:
        logger.debug("Webhook filtered: no status in changelog")
        return None

    initiative_key = issue.get("key", "")
    if not initiative_key:
        return None

    return {
        "initiative_key": initiative_key,
        "new_status": new_status,
        "project_key": project_key,
    }


async def handle_jira_webhook_request(request: Request) -> Response:
    """Handle POST /jira/webhook. Parse payload, filter, hand off to status_notify."""
    if request.method != "POST":
        return Response(status_code=405)

    try:
        body = await request.body()
        payload = json.loads(body) if body else None
    except (json.JSONDecodeError, ValueError):
        logger.warning("Jira webhook: invalid JSON")
        return Response(status_code=400)

    event = parse_jira_webhook(payload)
    if event is None:
        # Filtered or invalid - still return 200 so Jira does not retry
        return Response(status_code=200)

    try:
        # Offload to thread pool to avoid blocking event loop (Jira API, Slack API, retries)
        await asyncio.to_thread(run_status_notify, event)
    except Exception:
        logger.exception("status_notify failed after retries; enqueueing for retry")
        # Enqueue to SQS for async retry (Story 5.7); return 200 promptly so Jira does not retry
        enqueue_status_event(event)
    return Response(status_code=200)
