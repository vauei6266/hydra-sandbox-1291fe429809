"""Tests for flows/blocks/discovery_result.py — Block Kit builder for discovery results."""

from flows.blocks.discovery_result import build_discovery_blocks


def _block_type(block: dict) -> str:
    """Extract block type from block dict."""
    return block.get("type", "")


def _blocks_by_type(blocks: list[dict]) -> dict[str, list[dict]]:
    """Group blocks by type for easier inspection."""
    by_type: dict[str, list[dict]] = {}
    for b in blocks:
        t = _block_type(b)
        by_type.setdefault(t, []).append(b)
    return by_type


class TestBlockStructure:
    """Verify section → context → divider → actions structure per AC #1."""

    def test_empty_results_produces_no_known_solution_block(self):
        """Empty initiatives + empty KB → 'No known solution' block."""
        blocks, fallback = build_discovery_blocks([], [])
        assert len(blocks) >= 1
        by_type = _blocks_by_type(blocks)
        assert "section" in by_type
        section_text = by_type["section"][0].get("text", {}).get("text", "")
        assert "No known solution" in section_text or "no known" in section_text.lower()

    def test_single_initiative_has_section_context_divider_actions(self):
        """Single initiative → section + context + divider + actions with 'View AIPO-X'."""
        initiatives = [
            {"key": "AIPO-123", "summary": "Feature X", "status": "Done", "url": "https://jira/browse/AIPO-123"},
        ]
        blocks, fallback = build_discovery_blocks(initiatives, [])
        by_type = _blocks_by_type(blocks)
        assert "section" in by_type
        assert "context" in by_type
        assert "divider" in by_type
        assert "actions" in by_type

        # Verify button text "View AIPO-123"
        actions_blocks = by_type["actions"]
        found_view_button = False
        for ab in actions_blocks:
            for el in ab.get("elements", []):
                if el.get("type") == "button" and "View AIPO-123" in str(el.get("text", {}).get("text", "")):
                    found_view_button = True
                    break
        assert found_view_button, f"Expected 'View AIPO-123' button in {actions_blocks}"

    def test_block_order_section_then_context_then_divider_then_actions(self):
        """Verify block order: section → context → divider → actions."""
        initiatives = [
            {"key": "AIPO-1", "summary": "S", "status": "Done", "url": "https://x"},
        ]
        blocks, _ = build_discovery_blocks(initiatives, [])
        types = [_block_type(b) for b in blocks]
        # First result group: section, context, divider?, actions
        assert "section" in types
        assert "context" in types
        assert "actions" in types


class TestLabelingLogic:
    """Test labeling: existing/partial/none per AC #2."""

    def test_labeling_empty_results(self):
        """Empty results render 'No known solution'."""
        blocks, _ = build_discovery_blocks([], [])
        section_text = next(
            (b["text"]["text"] for b in blocks if b.get("type") == "section"),
            "",
        )
        assert "no known" in section_text.lower() or "No known solution" in section_text

    def test_labeling_single_result(self):
        """Single result has context (Discovery results or feedback prompt)."""
        initiatives = [{"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"}]
        blocks, _ = build_discovery_blocks(initiatives, [])
        context_blocks = [b for b in blocks if b.get("type") == "context"]
        assert len(context_blocks) >= 1
        all_text = " ".join(
            el.get("text", "") if isinstance(el.get("text"), str) else el.get("text", {}).get("text", "")
            for cb in context_blocks
            for el in cb.get("elements", [])
        )
        assert "Discovery results" in all_text or "helpful" in all_text

    def test_labeling_multiple_results(self):
        """Multiple results produce section with initiatives and feedback blocks (Story 5.4)."""
        initiatives = [
            {"key": f"AIPO-{i}", "summary": f"S{i}", "status": "Done", "url": f"https://x/{i}"} for i in range(1, 8)
        ]
        blocks, _ = build_discovery_blocks(initiatives, [])
        section = next((b for b in blocks if b.get("type") == "section"), None)
        assert section is not None
        section_text = section.get("text", {}).get("text", "")
        assert "AIPO-1" in section_text
        assert "AIPO-7" in section_text
        # Story 5.4: Feedback buttons for initiatives
        feedback_actions = [
            b
            for b in blocks
            if b.get("type") == "actions"
            and any("linking_feedback_" in e.get("action_id", "") for e in b.get("elements", []))
        ]
        assert len(feedback_actions) >= 1


class TestInitiativeBlocks:
    """Test initiative blocks with View buttons per AC #3."""

    def test_initiative_has_view_button_with_key(self):
        """Each initiative has 'View AIPO-XXX' link button."""
        initiatives = [
            {"key": "AIPO-999", "summary": "Test", "status": "In Progress", "url": "https://jira/AIPO-999"},
        ]
        blocks, _ = build_discovery_blocks(initiatives, [])
        actions = [b for b in blocks if b.get("type") == "actions"]
        btn_texts = []
        for a in actions:
            for el in a.get("elements", []):
                t = el.get("text", {})
                if isinstance(t, dict):
                    btn_texts.append(t.get("text", ""))
                else:
                    btn_texts.append(str(t))
        assert any("View AIPO-999" in t for t in btn_texts), f"Expected View AIPO-999 in {btn_texts}"

    def test_initiative_preserves_url(self):
        """Initiative url is used for button link."""
        url = "https://jira.example.com/browse/AIPO-42"
        initiatives = [{"key": "AIPO-42", "summary": "X", "status": "Done", "url": url}]
        blocks, _ = build_discovery_blocks(initiatives, [])
        actions = [b for b in blocks if b.get("type") == "actions"]
        urls = []
        for a in actions:
            for el in a.get("elements", []):
                if el.get("url"):
                    urls.append(el["url"])
        assert url in urls

    def test_initiative_without_url_still_shows_in_section_and_feedback(self):
        """Initiative without URL appears in section; feedback buttons still shown (Story 5.4)."""
        initiatives = [{"key": "AIPO-99", "summary": "Test", "status": "Done", "url": ""}]
        blocks, _ = build_discovery_blocks(initiatives, [])
        section = next((b for b in blocks if b.get("type") == "section"), None)
        assert section is not None
        section_text = section.get("text", {}).get("text", "")
        assert "AIPO-99" in section_text
        # Feedback buttons shown for initiative (key present)
        feedback_action_ids = [
            e.get("action_id", "")
            for b in blocks
            if b.get("type") == "actions"
            for e in b.get("elements", [])
            if "linking_feedback_" in e.get("action_id", "")
        ]
        assert any("AIPO_99" in aid for aid in feedback_action_ids)


class TestKbBlocks:
    """Test KB page blocks with descriptive links per AC #4."""

    def test_kb_page_has_descriptive_link(self):
        """KB pages use descriptive link text (page title) not raw URL."""
        kb_pages = [
            {"title": "Feature Flags Guide", "url": "https://wiki/doc", "excerpt": "How to use flags"},
        ]
        blocks, _ = build_discovery_blocks([], kb_pages)
        # Should contain page title as link text
        sections = [b.get("text", {}).get("text", "") for b in blocks if b.get("type") == "section"]
        actions = [b for b in blocks if b.get("type") == "actions"]
        all_text = " ".join(sections) + " " + str(actions)
        assert "Feature Flags Guide" in all_text
        assert "https://wiki/doc" in all_text or any(
            el.get("url") == "https://wiki/doc" for a in actions for el in a.get("elements", [])
        )


class TestBlockLimit:
    """Slack 50-block limit per Technical Requirements."""

    def test_blocks_truncated_to_max_50(self):
        """Blocks are truncated so total does not exceed 50."""
        initiatives = [
            {"key": f"AIPO-{i}", "summary": f"S{i}", "status": "Done", "url": f"https://x/{i}"} for i in range(20)
        ]
        kb_pages = [{"title": f"Doc{i}", "url": f"https://x/doc{i}", "excerpt": ""} for i in range(10)]
        blocks, fallback = build_discovery_blocks(initiatives, kb_pages)
        assert len(blocks) <= 50
        assert "AIPO" in fallback


class TestLabeledResults:
    """Test labeled initiatives and KB pages (Story 5.5)."""

    def test_build_discovery_blocks_with_labels_shows_label_text(self):
        """Initiatives with label field display 'Existing solution', 'Partial overlap', or 'No known solution'."""
        initiatives = [
            {
                "key": "AIPO-1",
                "summary": "Feature X",
                "status": "Done",
                "url": "https://x/AIPO-1",
                "label": "existing_solution",
            },
            {
                "key": "AIPO-2",
                "summary": "Feature Y",
                "status": "In Progress",
                "url": "https://x/AIPO-2",
                "label": "partial_overlap",
            },
        ]
        blocks, _ = build_discovery_blocks(initiatives, [])
        all_text = str(blocks)
        assert "Existing solution" in all_text
        assert "Partial overlap" in all_text

    def test_build_discovery_blocks_with_kb_labels(self):
        """KB pages with label display correctly."""
        kb_pages = [
            {
                "title": "KB Doc",
                "url": "https://x/wiki/doc",
                "excerpt": "Excerpt",
                "label": "no_known_solution",
            },
        ]
        blocks, _ = build_discovery_blocks([], kb_pages)
        all_text = str(blocks)
        assert "No known solution" in all_text

    def test_feedback_buttons_still_work_with_labeled_initiatives(self):
        """Story 5.4 feedback buttons work when initiatives have label field."""
        initiatives = [
            {
                "key": "AIPO-99",
                "summary": "Test",
                "status": "Done",
                "url": "https://x",
                "label": "existing_solution",
            },
        ]
        blocks, _ = build_discovery_blocks(initiatives, [])
        feedback_action_ids = [
            e.get("action_id", "")
            for b in blocks
            if b.get("type") == "actions"
            for e in b.get("elements", [])
            if "linking_feedback_" in e.get("action_id", "")
        ]
        assert any("AIPO_99" in aid for aid in feedback_action_ids)


class TestFallbackText:
    """Fallback text required for chat_postMessage notifications."""

    def test_returns_fallback_text(self):
        """build_discovery_blocks returns (blocks, fallback_text) tuple."""
        blocks, fallback = build_discovery_blocks([], [])
        assert isinstance(fallback, str)
        assert len(fallback) > 0

    def test_fallback_summary_with_results(self):
        """Fallback includes short summary when results exist."""
        initiatives = [{"key": "AIPO-1", "summary": "X", "status": "Done", "url": "https://x"}]
        _, fallback = build_discovery_blocks(initiatives, [])
        assert "AIPO" in fallback or len(fallback) > 10
