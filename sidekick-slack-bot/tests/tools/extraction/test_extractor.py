"""Tests for tools/extraction/extractor.py (Story 5.6)."""

from unittest.mock import patch

from tools.extraction.extractor import (
    ExtractedInitiative,
    ExtractionResult,
    extract_initiative,
    get_missing_guideable_fields,
)


class TestExtractInitiative:
    """Test extract_initiative with mocked Bedrock."""

    def test_returns_extraction_result_when_bedrock_succeeds(self):
        """When Bedrock returns valid JSON, return ExtractionResult."""
        raw = {
            "summary": "Add SSO",
            "problem_statement": "Auth is fragmented",
            "description": "Need SSO for all apps",
            "tech_stack": ["SAML", "OIDC"],
            "cross_team_impact": "Multi-team",
            "tool_project_type": "Internal",
            "owning_team": "Platform",
        }
        with patch("tools.extraction.extractor._invoke_bedrock_extraction", return_value=raw):
            result = extract_initiative("Add SSO for all apps", actor_id="U1")

        assert result is not None
        assert isinstance(result, ExtractionResult)
        assert result.extracted.summary == "Add SSO"
        assert result.extracted.tech_stack == ["SAML", "OIDC"]
        assert result.extracted.cross_team_impact == "Multi-team"
        assert result.missing_fields == []

    def test_returns_none_when_bedrock_fails(self):
        """When Bedrock raises, return None."""
        with patch("tools.extraction.extractor._invoke_bedrock_extraction", return_value=None):
            result = extract_initiative("Add SSO", actor_id="U1")
        assert result is None

    def test_returns_none_when_bedrock_raises(self):
        """When Bedrock raises exception, return None."""
        with patch("tools.extraction.extractor._invoke_bedrock_extraction", side_effect=Exception("API error")):
            result = extract_initiative("Add SSO", actor_id="U1")
        assert result is None

    def test_missing_fields_included_when_guideable_empty(self):
        """When cross_team_impact, tool_project_type, owning_team empty, missing_fields populated."""
        raw = {
            "summary": "Add SSO",
            "problem_statement": "Auth",
            "description": "Need SSO",
            "tech_stack": [],
            "cross_team_impact": None,
            "tool_project_type": None,
            "owning_team": None,
        }
        with patch("tools.extraction.extractor._invoke_bedrock_extraction", return_value=raw):
            result = extract_initiative("Add SSO", actor_id="U1")

        assert result is not None
        assert "cross_team_impact" in result.missing_fields
        assert "tool_project_type" in result.missing_fields
        assert "owning_team" in result.missing_fields

    def test_empty_description_returns_none(self):
        """Empty or whitespace-only description returns None."""
        assert extract_initiative("", actor_id="U1") is None
        assert extract_initiative("   ", actor_id="U1") is None


class TestGetMissingGuideableFields:
    """Test get_missing_guideable_fields."""

    def test_returns_empty_when_all_fields_set(self):
        """When all guideable fields have values, return empty list."""
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact="Single",
            tool_project_type="Internal",
            owning_team="Platform",
        )
        assert get_missing_guideable_fields(extracted) == []

    def test_returns_missing_fields_when_empty(self):
        """When guideable fields empty, return them."""
        extracted = ExtractedInitiative(
            summary="X",
            problem_statement="",
            description="",
            tech_stack=[],
            cross_team_impact=None,
            tool_project_type=None,
            owning_team=None,
        )
        missing = get_missing_guideable_fields(extracted)
        assert "cross_team_impact" in missing
        assert "tool_project_type" in missing
        assert "owning_team" in missing
