import re

from slack_bolt import App

from listeners.messages.initiative_clarification import (
    _is_initiative_clarification_reply,
    handle_initiative_clarification_reply,
)
from listeners.messages.sample_message import sample_message_callback


# To receive messages from a channel or dm your app must be a member!
def register(app: App):
    app.message(re.compile("(hi|hello|hey)"))(sample_message_callback)
    # Story 5.3: Initiative clarification replies (guided prompts)
    app.message("", matchers=[_is_initiative_clarification_reply])(handle_initiative_clarification_reply)
