"""Tests for status_notify flow (Story 4.1, 4.2)."""

from unittest.mock import Mock, patch

from flows.status_notify import (
    _extract_blueprint_and_kb_from_issue,
    _extract_urls_from_adf,
    run_status_notify,
)


class TestRunStatusNotify:
    """Test run_status_notify enriches event and calls lookupByEmail."""

    def test_enriches_event_with_reporter_and_slack_id(self):
        """run_status_notify calls get_issue, lookupByEmail, and logs enriched event."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-123",
            "reporter": {
                "accountId": "acc1",
                "emailAddress": "user@example.com",
                "displayName": "User",
            },
            "status": "Approved",
            "resolution": "Done",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U12345"}}

        event = {"initiative_key": "AIPO-123", "new_status": "Approved", "project_key": "AIPO"}

        run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_jira.get_issue.assert_called_once_with("AIPO-123", include_issuelinks=True)
        mock_slack.users_lookupByEmail.assert_called_once_with(email="user@example.com")
        mock_slack.chat_postMessage.assert_called_once()
        call_kw = mock_slack.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "U12345"
        assert "blocks" in call_kw
        assert "text" in call_kw

    def test_handles_missing_reporter_gracefully(self):
        """run_status_notify handles issue with no reporter."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-456",
            "reporter": None,
            "status": "Declined",
            "fields": {},
        }

        mock_slack = Mock()
        event = {"initiative_key": "AIPO-456", "new_status": "Declined", "project_key": "AIPO"}

        run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_jira.get_issue.assert_called_once()
        mock_slack.users_lookupByEmail.assert_not_called()

    def test_handles_lookup_by_email_failure_gracefully(self):
        """run_status_notify continues when users_lookupByEmail fails."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-789",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Approved",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("Slack API error")

        event = {"initiative_key": "AIPO-789", "new_status": "Approved", "project_key": "AIPO"}

        run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.users_lookupByEmail.assert_called_once()
        # Should not raise

    def test_approved_sends_dm_to_reporter(self):
        """When new_status is Approved and reporter_slack_id exists, chat_postMessage sends approval blocks."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-200",
            "reporter": {"emailAddress": "dev@example.com"},
            "status": "Approved",
            "summary": "New SSO feature",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U999"}}

        event = {"initiative_key": "AIPO-200", "new_status": "Approved", "project_key": "AIPO"}

        with patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_called_once()
        call_kw = mock_slack.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "U999"
        assert len(call_kw["blocks"]) > 0
        assert "Approved" in call_kw["text"] or "approval" in call_kw["text"].lower()

    def test_approved_blocks_use_config_green_stack_urls(self):
        """Approval blocks include GREEN_STACK URLs from config (Story 5.2 integration)."""
        custom_url = "https://custom-standards.example.com/green"
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-500",
            "reporter": {"emailAddress": "dev@example.com"},
            "status": "Approved",
            "summary": "New feature",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }
        mock_slack = Mock()
        mock_slack.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U123"}}
        event = {"initiative_key": "AIPO-500", "new_status": "Approved", "project_key": "AIPO"}

        with (
            patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"),
            patch("flows.status_notify.GREEN_STACK", {"Green stack": custom_url, "View standards": custom_url}),
        ):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_called_once()
        blocks = mock_slack.chat_postMessage.call_args.kwargs["blocks"]

        def _texts_from_blocks(blks):
            for b in blks:
                if isinstance(b, dict):
                    txt = b.get("text")
                    if isinstance(txt, str):
                        yield txt
                    elif isinstance(txt, dict):
                        yield txt.get("text", "")
                    for el in b.get("elements", []):
                        if isinstance(el, dict) and isinstance(el.get("text"), str):
                            yield el["text"]

        blocks_text = " ".join(_texts_from_blocks(blocks))
        assert custom_url in blocks_text, f"Config GREEN_STACK URL not in approval blocks: {blocks_text[:300]}"

    def test_approved_no_reporter_slack_id_logs_warning(self):
        """When Approved, reporter_slack_id is None, and no fallback channel, do not call chat_postMessage."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-300",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Approved",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-300", "new_status": "Approved", "project_key": "AIPO"}

        with patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", ""):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_not_called()

    def test_declined_no_reporter_slack_id_logs_warning(self):
        """When Declined, reporter_slack_id is None, and no fallback channel, do not call chat_postMessage."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-700",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Declined",
            "resolution": "Declined",
            "summary": "Out of scope",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-700", "new_status": "Declined", "project_key": "AIPO"}

        with patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", ""):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_not_called()

    def test_retries_on_handoff_failure(self):
        """run_status_notify retries when handoff fails (Task 4)."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-111",
            "reporter": None,
            "status": "Approved",
            "fields": {},
        }

        with patch("flows.status_notify._do_handoff") as mock_handoff:
            mock_handoff.side_effect = [Exception("fail1"), Exception("fail2"), None]
            event = {"initiative_key": "AIPO-111", "new_status": "Approved", "project_key": "AIPO"}
            run_status_notify(event, jira_client=mock_jira, slack_client=Mock())
            assert mock_handoff.call_count == 3

    def test_declined_sends_dm_to_reporter(self):
        """When new_status is Declined and reporter_slack_id exists, chat_postMessage sends rejection blocks."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-500",
            "reporter": {"emailAddress": "dev@example.com"},
            "status": "Declined",
            "resolution": "Declined",
            "summary": "Feature request",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U888"}}

        event = {"initiative_key": "AIPO-500", "new_status": "Declined", "project_key": "AIPO"}

        with patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_jira.get_issue.assert_called_once_with("AIPO-500", include_issuelinks=True)
        mock_slack.chat_postMessage.assert_called_once()
        call_kw = mock_slack.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "U888"
        assert len(call_kw["blocks"]) > 0
        assert "Declined" in call_kw["text"] or "declined" in call_kw["text"].lower()
        # Verify rejection-specific block structure (section with reason, not approval blocks)
        block_types = [b.get("type") for b in call_kw["blocks"]]
        assert "section" in block_types
        section = next(b for b in call_kw["blocks"] if b.get("type") == "section")
        section_text = section.get("text", {}).get("text", "")
        assert "AIPO-500" in section_text
        assert "Declined" in section_text or "declined" in section_text.lower()

    def test_declined_uses_fallback_channel_when_reporter_slack_id_missing(self):
        """When Declined, reporter_slack_id is None but fallback channel set, post to fallback."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-600",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Declined",
            "resolution": "Won't Do",
            "summary": "Out of scope",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-600", "new_status": "Declined", "project_key": "AIPO"}

        with (
            patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"),
            patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", "C_FALLBACK456"),
        ):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_called_once()
        assert mock_slack.chat_postMessage.call_args.kwargs["channel"] == "C_FALLBACK456"

    def test_approved_uses_fallback_channel_when_reporter_slack_id_missing(self):
        """When reporter_slack_id is None but APPROVAL_FALLBACK_CHANNEL set, post to fallback."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-400",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Approved",
            "summary": "Feature",
            "issuelinks": [],
            "labels": [],
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-400", "new_status": "Approved", "project_key": "AIPO"}

        with (
            patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"),
            patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", "C_FALLBACK123"),
        ):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_called_once()
        assert mock_slack.chat_postMessage.call_args.kwargs["channel"] == "C_FALLBACK123"

    def test_generic_status_sends_dm_to_reporter(self):
        """When new_status is In Progress (generic), chat_postMessage sends generic blocks (Story 4.4)."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-700",
            "reporter": {"emailAddress": "dev@example.com"},
            "status": "In Progress",
            "summary": "New initiative",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U777"}}

        event = {"initiative_key": "AIPO-700", "new_status": "In Progress", "project_key": "AIPO"}

        with patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_jira.get_issue.assert_called_once_with("AIPO-700", include_issuelinks=False)
        mock_slack.chat_postMessage.assert_called_once()
        call_kw = mock_slack.chat_postMessage.call_args.kwargs
        assert call_kw["channel"] == "U777"
        assert len(call_kw["blocks"]) > 0
        assert "In Progress" in call_kw["text"] or "moved to" in call_kw["text"]

    def test_generic_no_reporter_slack_id_logs_warning(self):
        """When generic status, reporter_slack_id is None, and no fallback channel, do not call chat_postMessage."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-800",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Backlog",
            "summary": "Feature",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-800", "new_status": "Backlog", "project_key": "AIPO"}

        with patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", ""):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_not_called()

    def test_generic_uses_fallback_channel_when_reporter_slack_id_missing(self):
        """When generic status, reporter_slack_id is None but fallback channel set, post to fallback."""
        mock_jira = Mock()
        mock_jira.get_issue.return_value = {
            "key": "AIPO-900",
            "reporter": {"emailAddress": "unknown@example.com"},
            "status": "Done",
            "summary": "Completed initiative",
            "fields": {},
        }

        mock_slack = Mock()
        mock_slack.users_lookupByEmail.side_effect = Exception("not found")

        event = {"initiative_key": "AIPO-900", "new_status": "Done", "project_key": "AIPO"}

        with (
            patch("flows.status_notify.JIRA_BASE_URL", "https://jira.example.com"),
            patch("flows.status_notify.APPROVAL_FALLBACK_CHANNEL", "C_FALLBACK789"),
        ):
            run_status_notify(event, jira_client=mock_jira, slack_client=mock_slack)

        mock_slack.chat_postMessage.assert_called_once()
        assert mock_slack.chat_postMessage.call_args.kwargs["channel"] == "C_FALLBACK789"


class TestExtractBlueprintAndKb:
    """Tests for _extract_blueprint_and_kb_from_issue and _extract_urls_from_adf."""

    def test_extract_urls_from_adf_link_marks(self):
        """Extract URLs from ADF text nodes with link marks."""
        adf = {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "text",
                            "text": "See ",
                        },
                        {
                            "type": "text",
                            "text": "KB doc",
                            "marks": [{"type": "link", "attrs": {"href": "https://confluence.example.com/wiki/doc"}}],
                        },
                    ],
                },
            ],
        }
        urls = _extract_urls_from_adf(adf)
        assert "https://confluence.example.com/wiki/doc" in urls

    def test_extract_blueprint_and_kb_from_description(self):
        """Extract blueprint and KB URLs from issue description."""
        issue = {
            "fields": {
                "description": {
                    "type": "doc",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Link",
                                    "marks": [
                                        {"type": "link", "attrs": {"href": "https://confluence.atlassian.net/wiki/page"}}
                                    ],
                                },
                                {
                                    "type": "text",
                                    "text": " and ",
                                },
                                {
                                    "type": "text",
                                    "text": "Blueprint",
                                    "marks": [{"type": "link", "attrs": {"href": "https://other.com/blueprint"}}],
                                },
                            ],
                        },
                    ],
                },
            },
        }
        blueprints, kb_refs = _extract_blueprint_and_kb_from_issue(issue)
        assert "https://other.com/blueprint" in blueprints
        assert "https://confluence.atlassian.net/wiki/page" in kb_refs
