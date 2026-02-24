"""Tests for flows/dedup.py — similarity threshold heuristic."""

from flows.dedup import get_strong_match


class TestGetStrongMatch:
    def test_returns_none_when_no_results(self):
        """No results → no strong match."""
        assert get_strong_match("some description", []) is None
        assert get_strong_match("anything", []) is None

    def test_returns_none_when_description_empty_or_too_short(self):
        """Description too short → no strong match (proceed to create)."""
        results = [{"key": "AIPO-1", "summary": "X", "status": "Open", "url": "https://jira/browse/AIPO-1"}]
        assert get_strong_match("", results) is None
        assert get_strong_match("   ", results) is None
        assert get_strong_match("short", results) is None  # 5 chars < 10

    def test_returns_top_result_when_description_sufficient(self):
        """Description >= DEDUP_MIN_QUERY_LENGTH and results exist → strong match."""
        results = [
            {
                "key": "AIPO-123",
                "summary": "Similar initiative",
                "status": "In Progress",
                "url": "https://jira/browse/AIPO-123",
            },
            {"key": "AIPO-124", "summary": "Another", "status": "Done", "url": "https://jira/browse/AIPO-124"},
        ]
        match = get_strong_match("Add new authentication flow for SSO", results)
        assert match is not None
        assert match["key"] == "AIPO-123"
        assert match["summary"] == "Similar initiative"

    def test_exact_min_length(self):
        """Exactly DEDUP_MIN_QUERY_LENGTH chars passes threshold."""
        results = [{"key": "AIPO-1", "summary": "X", "status": "Open", "url": ""}]
        # 10 chars
        assert get_strong_match("0123456789", results) == results[0]
        # 9 chars
        assert get_strong_match("012345678", results) is None
