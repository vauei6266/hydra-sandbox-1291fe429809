"""Tests for tools/semantic_rank/ranker.py — semantic ranking with Bedrock."""

from unittest.mock import patch

from tools.semantic_rank.ranker import rank_discovery_results


class TestRankDiscoveryResults:
    """Test rank_discovery_results with mocked Bedrock."""

    def test_ranks_and_labels_initiatives_and_kb_pages(self):
        """LLM returns ranked results with labels; output is ordered and labeled."""
        initiatives = [
            {"key": "AIPO-1", "summary": "Feature X", "status": "Done", "url": "https://x/AIPO-1"},
            {"key": "AIPO-2", "summary": "Feature Y", "status": "In Progress", "url": "https://x/AIPO-2"},
        ]
        kb_pages = [
            {"title": "KB Doc", "url": "https://x/wiki/doc", "excerpt": "Relevant excerpt"},
        ]
        # Mock Bedrock response: AIPO-2 first (existing_solution), AIPO-1 partial, KB Doc no_known
        mock_json = '[{"id":"AIPO-2","label":"existing_solution","rank":1},{"id":"AIPO-1","label":"partial_overlap","rank":2},{"id":"KB Doc","label":"no_known_solution","rank":3}]'

        with patch("tools.semantic_rank.ranker._invoke_bedrock") as mock_invoke:
            mock_invoke.return_value = mock_json
            ranked_init, ranked_kb = rank_discovery_results("feature flags", initiatives, kb_pages, actor_id="U1")

        # Order: AIPO-2 first, AIPO-1 second
        assert ranked_init[0]["key"] == "AIPO-2"
        assert ranked_init[0]["label"] == "existing_solution"
        assert ranked_init[1]["key"] == "AIPO-1"
        assert ranked_init[1]["label"] == "partial_overlap"
        # KB page
        assert ranked_kb[0]["title"] == "KB Doc"
        assert ranked_kb[0]["label"] == "no_known_solution"

    def test_fallback_when_bedrock_raises_returns_raw_results(self):
        """When Bedrock raises, return initiatives and kb_pages unchanged (no labels)."""
        initiatives = [
            {"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"},
        ]
        kb_pages = [{"title": "Doc", "url": "https://x", "excerpt": "Excerpt"}]

        with patch("tools.semantic_rank.ranker._invoke_bedrock", side_effect=Exception("Bedrock unavailable")):
            ranked_init, ranked_kb = rank_discovery_results("query", initiatives, kb_pages, actor_id="U1")

        assert ranked_init == initiatives
        assert ranked_kb == kb_pages
        assert "label" not in ranked_init[0]
        assert "label" not in ranked_kb[0]

    def test_empty_results_returns_empty(self):
        """Empty initiatives and kb_pages return empty lists."""
        with patch("tools.semantic_rank.ranker._invoke_bedrock") as mock_invoke:
            ranked_init, ranked_kb = rank_discovery_results("query", [], [], actor_id="U1")

        assert ranked_init == []
        assert ranked_kb == []
        mock_invoke.assert_not_called()

    def test_fallback_when_llm_returns_malformed_json(self):
        """When LLM returns malformed JSON, fallback to raw results (no labels)."""
        initiatives = [{"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"}]
        kb_pages = [{"title": "Doc", "url": "https://x", "excerpt": "Excerpt"}]

        with patch("tools.semantic_rank.ranker._invoke_bedrock", return_value="not valid json"):
            ranked_init, ranked_kb = rank_discovery_results("query", initiatives, kb_pages, actor_id="U1")

        assert ranked_init == initiatives
        assert ranked_kb == kb_pages
        assert "label" not in ranked_init[0]
        assert "label" not in ranked_kb[0]

    def test_fallback_when_llm_returns_non_array_json(self):
        """When LLM returns valid JSON but not an array, fallback to raw results."""
        initiatives = [{"key": "AIPO-1", "summary": "X", "url": "https://x"}]
        kb_pages = []

        with patch("tools.semantic_rank.ranker._invoke_bedrock", return_value='{"results": []}'):
            ranked_init, ranked_kb = rank_discovery_results("query", initiatives, kb_pages, actor_id="U1")

        assert ranked_init == initiatives
        assert ranked_kb == kb_pages

    def test_duplicate_keys_preserved_all_items(self):
        """When initiatives have duplicate keys, all items are preserved (no silent data loss)."""
        initiatives = [
            {"key": "AIPO-1", "summary": "First", "url": "https://x/1"},
            {"key": "AIPO-1", "summary": "Second", "url": "https://x/2"},
        ]
        kb_pages = []
        mock_json = '[{"id":"AIPO-1","label":"existing_solution","rank":1}]'

        with patch("tools.semantic_rank.ranker._invoke_bedrock", return_value=mock_json):
            ranked_init, ranked_kb = rank_discovery_results("query", initiatives, kb_pages, actor_id="U1")

        assert len(ranked_init) == 2
        assert ranked_init[0]["label"] == "existing_solution"
        assert ranked_init[1]["label"] == "no_known_solution"
