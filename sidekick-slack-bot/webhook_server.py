"""Standalone Jira webhook HTTP server (Story 4.1).

Run alongside app.py (Socket Mode) for local development:

  uvicorn webhook_server:app --host 0.0.0.0 --port 3000

  # Or: python webhook_server.py

Use ngrok or similar to expose a public URL for Jira webhooks:
  ngrok http 3000

Jira: Settings > System > WebHooks > Create webhook
  URL: https://<ngrok-host>/jira/webhook
  Events: Issue updated
  JQL: project = AIPO AND issuetype = Initiative
"""

from starlette.applications import Starlette
from starlette.routing import Route

from config.logging import configure_logging
from tools.jira.webhook_handler import handle_jira_webhook_request

configure_logging(level="DEBUG")

app = Starlette(
    routes=[
        Route("/jira/webhook", handle_jira_webhook_request, methods=["POST"]),
    ]
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=3000)
