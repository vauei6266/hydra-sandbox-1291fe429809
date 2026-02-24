from slack_bolt import App

from .discovery_view import discover_view_callback
from .initiative_form import new_initiative_view_callback
from .sample_view import sample_view_callback


def register(app: App):
    app.view("sample_view_id")(sample_view_callback)
    app.view("discover_view")(discover_view_callback)
    app.view("new_initiative_view")(new_initiative_view_callback)
