import re

from slack_bolt import App

from flows.blocks.dedup_warning import ACTION_CANCEL, ACTION_CREATE_ANYWAY, ACTION_VIEW_EXISTING
from flows.blocks.guided_prompt import ACTION_SKIP_CLARIFICATION
from listeners.actions.feedback_actions import handle_linking_feedback
from listeners.actions.initiative_actions import (
    handle_dedup_cancel,
    handle_dedup_create_anyway,
    handle_dedup_view_existing,
    handle_skip_clarification,
)
from listeners.actions.sample_action import sample_action_callback

# Pattern for linking feedback (Story 5.4): linking_feedback_{key}_{value}
LINKING_FEEDBACK_PATTERN = re.compile(r"^linking_feedback_.+$")


def register(app: App):
    app.action("sample_action_id")(sample_action_callback)
    app.action(ACTION_VIEW_EXISTING)(handle_dedup_view_existing)
    app.action(ACTION_CREATE_ANYWAY)(handle_dedup_create_anyway)
    app.action(ACTION_CANCEL)(handle_dedup_cancel)
    app.action(ACTION_SKIP_CLARIFICATION)(handle_skip_clarification)
    app.action(LINKING_FEEDBACK_PATTERN)(handle_linking_feedback)
