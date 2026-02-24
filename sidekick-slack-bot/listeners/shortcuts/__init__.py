from slack_bolt import App

from .discovery import discover_shortcut_callback
from .new_initiative import new_initiative_shortcut_callback
from .sample_shortcut import sample_shortcut_callback


def register(app: App):
    app.shortcut("sample_shortcut_id")(sample_shortcut_callback)
    app.shortcut("discover_shortcut")(discover_shortcut_callback)
    app.shortcut("new_initiative_shortcut")(new_initiative_shortcut_callback)
