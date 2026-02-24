"""Tests for config.settings - verify env vars load with correct types."""

import importlib
import os
from unittest.mock import patch

import config.settings as settings_module

from config.settings import (
    CONFLUENCE_API_TOKEN,
    CONFLUENCE_BASE_URL,
    CONFLUENCE_SPACE_KEY,
    CONFLUENCE_USER_EMAIL,
    JIRA_API_TOKEN,
    JIRA_BASE_URL,
    JIRA_PROJECT_KEY,
    JIRA_USER_EMAIL,
    SLACK_APP_TOKEN,
    SLACK_BOT_TOKEN,
)


class TestSettings:
    """Verify config.settings loads env vars with sane defaults."""

    def test_slack_bot_token_is_string(self):
        """SLACK_BOT_TOKEN is always a string (empty if unset)."""
        assert isinstance(SLACK_BOT_TOKEN, str)

    def test_slack_app_token_is_string(self):
        """SLACK_APP_TOKEN is always a string (empty if unset)."""
        assert isinstance(SLACK_APP_TOKEN, str)

    def test_jira_settings_are_strings(self):
        """Jira config vars are strings."""
        assert isinstance(JIRA_BASE_URL, str)
        assert isinstance(JIRA_USER_EMAIL, str)
        assert isinstance(JIRA_API_TOKEN, str)

    def test_jira_project_key_is_string(self):
        """JIRA_PROJECT_KEY loads (default AIPO when unset)."""
        assert isinstance(JIRA_PROJECT_KEY, str)
        assert len(JIRA_PROJECT_KEY) > 0

    def test_jira_project_key_defaults_to_aipo_when_unset(self):
        """JIRA_PROJECT_KEY defaults to AIPO when env var is not set."""
        old_val = os.environ.pop("JIRA_PROJECT_KEY", None)
        try:
            with patch("config.settings.load_dotenv"):
                importlib.reload(settings_module)
                assert settings_module.JIRA_PROJECT_KEY == "AIPO"
        finally:
            if old_val is not None:
                os.environ["JIRA_PROJECT_KEY"] = old_val
            importlib.reload(settings_module)

    def test_confluence_settings_are_strings(self):
        """Confluence config vars are strings."""
        assert isinstance(CONFLUENCE_BASE_URL, str)
        assert isinstance(CONFLUENCE_USER_EMAIL, str)
        assert isinstance(CONFLUENCE_API_TOKEN, str)
        assert isinstance(CONFLUENCE_SPACE_KEY, str)
