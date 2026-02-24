"""Tests for flows/ticket_creation.py — extract+create flow (Story 3.3)."""

from unittest.mock import Mock, patch

from flows.ticket_creation import run_ticket_creation
from tools.extraction.extractor import ExtractionResult, ExtractedInitiative


class TestRunTicketCreation:
    @patch("flows.ticket_creation.extract_initiative")
    def test_no_client_skips_without_posting(self, mock_extract):
        """client=None → audit log skipped, no chat_postMessage."""
        run_ticket_creation(
            description="x",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=None,
        )
        mock_extract.assert_not_called()

    @patch("flows.ticket_creation.extract_initiative")
    def test_no_channel_skips_without_posting(self, mock_extract):
        """channel_id empty → audit log skipped, no chat_postMessage."""
        run_ticket_creation(
            description="x",
            user_id="U1",
            channel_id="",
            thread_ts="ts1",
            client=Mock(),
        )
        mock_extract.assert_not_called()

    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_success_posts_ticket_created(self, mock_extract, mock_search_kb, mock_jira_cls):
        """Extract → create → post success message."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="Add SSO",
                problem_statement="Need auth",
                description="OAuth2 flow",
                tech_stack=["Python"],
                cross_team_impact="Single team",
                tool_project_type="Internal Service",
                owning_team="Platform",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-99", "url": "https://jira/browse/AIPO-99"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="Add SSO for dashboard",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        # First: "Creating ticket…", last: Block Kit confirmation (Story 3.4)
        assert client.chat_postMessage.call_count >= 2
        success_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket created" in (c.kwargs.get("text") or "")
        ]
        assert len(success_calls) == 1
        assert "AIPO-99" in success_calls[0].kwargs["text"]
        # Story 3.4: posts Block Kit, not plain text only
        assert "blocks" in success_calls[0].kwargs
        assert len(success_calls[0].kwargs["blocks"]) >= 4

    @patch("flows.ticket_creation.extract_initiative")
    def test_extraction_failure_posts_refine_message(self, mock_extract):
        """Extraction failure → post 'Could not extract info'."""
        mock_extract.return_value = None

        client = Mock()
        run_ticket_creation(
            description="x",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        # First: "Creating ticket…", then: "Could not extract info"
        refine_calls = [
            c for c in client.chat_postMessage.call_args_list if "Could not extract" in (c.kwargs.get("text") or "")
        ]
        assert len(refine_calls) == 1
        assert refine_calls[0].kwargs["text"] == "Could not extract info. Please try rephrasing."

    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_jira_failure_posts_try_again(self, mock_extract, mock_search_kb, mock_jira_cls):
        """Jira create failure → post 'Ticket creation failed'."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="X",
                problem_statement="",
                description="",
                tech_stack=[],
                cross_team_impact="Single team",
                tool_project_type="Internal Tool",
                owning_team="",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.side_effect = Exception("Jira error")
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="test",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        fail_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket creation failed" in (c.kwargs.get("text") or "")
        ]
        assert len(fail_calls) == 1
        assert fail_calls[0].kwargs["text"] == "Ticket creation failed. Please try again."

    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_dedup_results_adds_potential_duplicate_label(self, mock_extract, mock_search_kb, mock_jira_cls):
        """dedup_results non-empty → labels include potential-duplicate."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="X",
                problem_statement="",
                description="",
                tech_stack=["Python"],
                cross_team_impact="Single team",
                tool_project_type="Internal Tool",
                owning_team="",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-1", "url": "https://x"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="test",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
            dedup_results=[{"key": "AIPO-100"}],
        )

        mock_jira.create_issue.assert_called_once()
        call_kw = mock_jira.create_issue.call_args.kwargs
        assert "potential-duplicate" in call_kw["labels"]
        assert "Python" in call_kw["labels"]

        # Create anyway path posts Block Kit confirmation (Story 3.4)
        success_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket created" in (c.kwargs.get("text") or "")
        ]
        assert len(success_calls) == 1
        assert "blocks" in success_calls[0].kwargs
        assert len(success_calls[0].kwargs["blocks"]) >= 4

    @patch("flows.ticket_creation.resolve_slack_user_to_jira_account_id")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_reporter_mapping_success_passes_reporter_to_create_issue(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_resolve_reporter
    ):
        """When reporter mapping succeeds, create_issue is called with reporter_account_id (Story 5.1)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="Add SSO",
                problem_statement="Need auth",
                description="OAuth2 flow",
                tech_stack=["Python"],
                cross_team_impact="Single team",
                tool_project_type="Internal Service",
                owning_team="Platform",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_resolve_reporter.return_value = "jira-account-123"
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-99", "url": "https://jira/browse/AIPO-99"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="Add SSO",
            user_id="U123",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_resolve_reporter.assert_called_once()
        mock_jira.create_issue.assert_called_once()
        assert mock_jira.create_issue.call_args.kwargs.get("reporter_account_id") == "jira-account-123"

    @patch("flows.ticket_creation.resolve_slack_user_to_jira_account_id")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_reporter_mapping_failure_still_creates_ticket(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_resolve_reporter
    ):
        """When reporter mapping fails, ticket is still created without reporter (Story 5.1 AC#3)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="X",
                problem_statement="",
                description="",
                tech_stack=[],
                cross_team_impact="Single team",
                tool_project_type="Internal Tool",
                owning_team="",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_resolve_reporter.return_value = None
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-1", "url": "https://x"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="test",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_jira.create_issue.assert_called_once()
        assert mock_jira.create_issue.call_args.kwargs.get("reporter_account_id") is None
        success_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket created" in (c.kwargs.get("text") or "")
        ]
        assert len(success_calls) == 1

    @patch("flows.ticket_creation.resolve_slack_user_to_jira_account_id")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_reporter_resolution_raises_still_creates_ticket(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_resolve_reporter
    ):
        """When reporter resolution raises, ticket is still created without reporter (Story 5.1 AC#3)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="X",
                problem_statement="",
                description="",
                tech_stack=[],
                cross_team_impact="Single team",
                tool_project_type="Internal Tool",
                owning_team="",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_resolve_reporter.side_effect = Exception("JiraClient init failed")
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-1", "url": "https://x"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="test",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_jira.create_issue.assert_called_once()
        assert mock_jira.create_issue.call_args.kwargs.get("reporter_account_id") is None
        success_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket created" in (c.kwargs.get("text") or "")
        ]
        assert len(success_calls) == 1

    @patch("flows.ticket_creation.post_guided_prompt")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_extraction_with_missing_fields_posts_guided_prompt(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_post_guided
    ):
        """Extraction with missing_fields → guided prompt posted, no ticket created (Story 5.3)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="Add SSO",
                problem_statement="Need auth",
                description="OAuth2 flow",
                tech_stack=["Python"],
                cross_team_impact=None,
                tool_project_type="Internal Service",
                owning_team=None,
            ),
            missing_fields=["cross_team_impact", "owning_team"],
        )
        mock_post_guided.return_value = True

        client = Mock()
        run_ticket_creation(
            description="Add SSO",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts123",
            client=client,
        )

        mock_post_guided.assert_called_once()
        call_kw = mock_post_guided.call_args.kwargs
        assert call_kw["missing_fields"] == ["cross_team_impact", "owning_team"]
        assert call_kw["channel_id"] == "C1"
        assert call_kw["thread_ts"] == "ts123"
        mock_jira_cls.assert_not_called()

    @patch("flows.ticket_creation.post_guided_prompt")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_extraction_with_all_fields_skips_guided_prompt_proceeds_to_create(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_post_guided
    ):
        """Extraction with no missing fields → no prompt, proceeds to create (Story 5.3 AC#5)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="Add SSO",
                problem_statement="Need auth",
                description="OAuth2 flow",
                tech_stack=["Python"],
                cross_team_impact="Single team",
                tool_project_type="Internal Service",
                owning_team="Platform",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-99", "url": "https://jira/browse/AIPO-99"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="Add SSO",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts123",
            client=client,
        )

        mock_post_guided.assert_not_called()
        mock_jira.create_issue.assert_called_once()
        success_calls = [
            c for c in client.chat_postMessage.call_args_list if "Ticket created" in (c.kwargs.get("text") or "")
        ]
        assert len(success_calls) == 1

    @patch("flows.ticket_creation.post_guided_prompt")
    @patch("flows.ticket_creation.extract_initiative")
    def test_extraction_failure_no_guided_prompt(self, mock_extract, mock_post_guided):
        """Extraction returns None → 'Could not extract info', no guided prompt (Story 5.3)."""
        mock_extract.return_value = None

        client = Mock()
        run_ticket_creation(
            description="x",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
        )

        mock_post_guided.assert_not_called()
        refine_calls = [
            c for c in client.chat_postMessage.call_args_list if "Could not extract" in (c.kwargs.get("text") or "")
        ]
        assert len(refine_calls) == 1

    @patch("flows.ticket_creation.post_guided_prompt")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    @patch("flows.ticket_creation.extract_initiative")
    def test_missing_fields_no_thread_ts_proceeds_to_create(
        self, mock_extract, mock_search_kb, mock_jira_cls, mock_post_guided
    ):
        """Missing fields but no thread_ts → no guided prompt, proceeds to create (Story 5.3)."""
        mock_extract.return_value = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="X",
                problem_statement="",
                description="",
                tech_stack=[],
                cross_team_impact=None,
                tool_project_type="Internal Tool",
                owning_team="",
            ),
            missing_fields=["cross_team_impact"],
        )
        mock_search_kb.return_value = []
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-1", "url": "https://x"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="test",
            user_id="U1",
            channel_id="C1",
            thread_ts=None,
            client=client,
        )

        mock_post_guided.assert_not_called()
        mock_jira.create_issue.assert_called_once()

    @patch("flows.ticket_creation.resolve_slack_user_to_jira_account_id")
    @patch("flows.ticket_creation.JiraClient")
    @patch("flows.ticket_creation.search_confluence_kb")
    def test_extraction_result_provided_posts_creating_ticket_first(
        self, mock_search_kb, mock_jira_cls, mock_resolve_reporter
    ):
        """When extraction_result provided (from clarification), post 'Creating ticket…' for immediate feedback."""
        extraction_result = ExtractionResult(
            extracted=ExtractedInitiative(
                summary="Add SSO",
                problem_statement="Need auth",
                description="OAuth2",
                tech_stack=["Python"],
                cross_team_impact="Single team",
                tool_project_type="Internal",
                owning_team="Platform",
            ),
            missing_fields=[],
        )
        mock_search_kb.return_value = []
        mock_resolve_reporter.return_value = None
        mock_jira = Mock()
        mock_jira.search_initiatives.return_value = []
        mock_jira.get_create_metadata.return_value = []
        mock_jira._build_custom_fields = Mock(return_value={})
        mock_jira.project_key = "AIPO"
        mock_jira.create_issue.return_value = {"key": "AIPO-99", "url": "https://jira/browse/AIPO-99"}
        mock_jira_cls.return_value = mock_jira

        client = Mock()
        run_ticket_creation(
            description="Add SSO",
            user_id="U1",
            channel_id="C1",
            thread_ts="ts1",
            client=client,
            extraction_result=extraction_result,
        )

        # First message must be "Creating ticket…" (immediate feedback when continuing from clarification)
        creating_calls = [c for c in client.chat_postMessage.call_args_list if c.kwargs.get("text") == "Creating ticket…"]
        assert len(creating_calls) == 1
        assert creating_calls[0].kwargs["thread_ts"] == "ts1"
        mock_jira.create_issue.assert_called_once()
