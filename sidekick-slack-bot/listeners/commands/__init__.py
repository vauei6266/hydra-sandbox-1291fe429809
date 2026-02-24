from slack_bolt import App

from .discovery import discover_command_callback
from .sample_command import sample_command_callback


def register(app: App):
    app.command("/sample-command")(sample_command_callback)
    app.command("/discover")(discover_command_callback)
