"""Unified Lambda handler for Slack (Bolt) + Jira webhook.

Routes API Gateway HTTP API v2 requests by path:
- /slack/events, /slack/interactions, /slack/shortcuts -> Bolt SlackRequestHandler
- /jira/webhook -> Jira webhook handler
- Unknown paths -> 404
"""

import asyncio
import base64
import json
import re

from slack_bolt.adapter.aws_lambda import SlackRequestHandler

from app import create_app
from config.logging import get_logger
from tools.jira.webhook_handler import handle_jira_webhook_request

logger = get_logger(__name__)

SLACK_PATHS = {"/slack/events", "/slack/interactions", "/slack/shortcuts"}
JIRA_PATH = "/jira/webhook"

_slack_handler = None


def _get_slack_handler():
    global _slack_handler
    if _slack_handler is None:
        app = create_app()
        _slack_handler = SlackRequestHandler(app=app)
    return _slack_handler


# API Gateway stage names that may prefix the path (e.g. /default/slack/events)
_STAGE_PREFIX = re.compile(r"^/(?:default|\$default|v1|prod|stage)(/.*)$")


def _normalize_path(path: str) -> str:
    """Strip API Gateway stage prefix (e.g. /default/slack/events -> /slack/events)."""
    if not path:
        return path
    match = _STAGE_PREFIX.match(path)
    if match:
        return match.group(1) or "/"
    return path


def _extract_path(event: dict) -> str:
    """Extract and normalize path from API Gateway HTTP API v2 event."""
    ctx = event.get("requestContext") or {}
    http = ctx.get("http") or ctx
    path = http.get("path") or event.get("rawPath") or event.get("path") or ""
    return _normalize_path(path)


def _build_starlette_request(event: dict):
    """Build a Starlette Request from API Gateway HTTP API v2 event."""
    from starlette.requests import Request

    ctx = event.get("requestContext") or {}
    http = ctx.get("http") or {}
    method = http.get("method", "POST")
    path = _extract_path(event)

    headers = event.get("headers") or {}
    header_list = [
        (k.lower().encode("latin-1"), v.encode("latin-1") if isinstance(v, str) else v)
        for k, v in headers.items()
    ]

    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body_bytes = base64.b64decode(body)
    else:
        body_bytes = body.encode("utf-8") if isinstance(body, str) else body

    async def receive():
        return {"type": "http.request", "body": body_bytes}

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": header_list,
        "query_string": (event.get("rawQueryString") or "").encode("utf-8"),
        "scheme": "https",
        "server": ("localhost", 443),
        "client": ("127.0.0.1", 0),
        "asgi": {"version": "3.0", "spec_version": "2.3"},
    }
    return Request(scope, receive)


def _response_to_api_gateway(response) -> dict:
    """Convert Starlette Response to API Gateway HTTP API v2 format."""
    headers = dict(response.headers)
    body = response.body
    if isinstance(body, bytes):
        body = body.decode("utf-8")
    return {
        "statusCode": response.status_code,
        "headers": headers,
        "body": body,
    }


def handler(event: dict, context) -> dict:
    """Lambda entry point. Routes by path and returns API Gateway HTTP API v2 response."""
    try:
        path = _extract_path(event)

        if path in SLACK_PATHS:
            slack_handler = _get_slack_handler()
            return slack_handler.handle(event, context)

        if path == JIRA_PATH:
            request = _build_starlette_request(event)
            response = asyncio.run(handle_jira_webhook_request(request))
            return _response_to_api_gateway(response)

        return {
            "statusCode": 404,
            "headers": {"content-type": "application/json"},
            "body": json.dumps({"error": "Not found"}),
        }
    except Exception:
        logger.exception("Lambda handler error")
        return {
            "statusCode": 500,
            "headers": {"content-type": "application/json"},
            "body": json.dumps({"error": "Internal server error"}),
        }
