"""
Slack bot (Socket Mode). For Jira webhooks, run webhook_server.py alongside.

  python app.py              # Slack (Socket Mode)
  python webhook_server.py   # Jira webhooks on port 3000; use ngrok for public URL
"""

import os

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from config.logging import configure_logging
from config.settings import SLACK_APP_TOKEN, SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET
from listeners import register_listeners


def create_app() -> App:
    """Create and configure the Bolt app. Safe to call from tests without side effects."""
    configure_logging(level="DEBUG")
    is_lambda = bool(os.environ.get("LAMBDA_TASK_ROOT"))
    if is_lambda:
        bolt_app = App(
            token=SLACK_BOT_TOKEN,
            signing_secret=SLACK_SIGNING_SECRET,
            process_before_response=True,
        )
    else:
        bolt_app = App(token=SLACK_BOT_TOKEN)
    register_listeners(bolt_app)
    return bolt_app


if __name__ == "__main__":
    app = create_app()
    SocketModeHandler(app, SLACK_APP_TOKEN).start()
