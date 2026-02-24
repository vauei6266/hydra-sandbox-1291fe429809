# Story 5.5: Semantic Search (LLM Over Results)

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want discovery results to be semantically ranked and categorized by an LLM,
so that I get relevant results even when my query doesn't match keywords exactly (FR3, NFR1).

## Acceptance Criteria

1. **Given** the discovery flow has raw Jira and Confluence API results (Stories 2.2, 2.3)
   **When** the bot prepares the response
   **Then** an LLM reasons over the results to rank by relevance and assign labels (Existing solution, Partial overlap, No known solution)

2. **And** the LLM uses the user query and result content; no vector store or pre-indexing

3. **And** results are ordered by relevance before building Block Kit blocks

4. **And** latency is acceptable (e.g., progress indicator "Searching…" covers wait)

5. **And** extraction uses Bedrock or equivalent per architecture

## Tasks / Subtasks

- [x] Task 1: Semantic rank tool with Bedrock (AC: #1, #2, #5)
  - [x] Create tools/semantic_rank/ (or tools/llm/) with rank_discovery_results(query, initiatives, kb_pages) → (ranked_initiatives, ranked_kb_pages) with label per item
  - [x] Use boto3 bedrock-runtime InvokeModel with Claude (anthropic.claude-3-sonnet or equivalent)
  - [x] Define prompt: user query + result content (key, summary, title, excerpt) → JSON output: [{id, label, rank}] where label ∈ {existing_solution, partial_overlap, no_known_solution}
  - [x] Handle Bedrock errors gracefully; fallback to pass-through (no ranking, no labels) when LLM unavailable
  - [x] Add boto3 or boto3-stubs[bedrock] to requirements.txt if not present

- [x] Task 2: Integrate semantic rank into discovery flow (AC: #1, #3)
  - [x] In flows/discovery.py run_discovery: after search_jira_initiatives + search_confluence_kb, call rank_discovery_results
  - [x] Pass ranked+labeled results to build_discovery_blocks
  - [x] Ensure "Searching…" progress indicator is shown before long work (lazy listener / ack pattern already in place)

- [x] Task 3: Update discovery blocks for labels (AC: #1, #3)
  - [x] Extend build_discovery_blocks to accept initiatives and kb_pages with optional label field
  - [x] Display each result with its label: "Existing solution", "Partial overlap", or "No known solution"
  - [x] Group or order by label per UX (compact layout); preserve section → context → divider → actions structure
  - [x] Ensure feedback buttons (Story 5.4) still work with labeled initiatives

- [x] Task 4: Config and error handling (AC: #4, #5)
  - [x] Add BEDROCK_MODEL_ID (or equivalent) to config/settings.py; default to Claude Sonnet
  - [x] Add audit_log for semantic_rank (action: search, status: started/completed/failed)
  - [x] Document fallback: when Bedrock fails, post raw results without labels (no user-facing error)

- [x] Task 5: Tests (AC: all)
  - [x] Test rank_discovery_results with mocked Bedrock: assert ranking and labels
  - [x] Test fallback when Bedrock raises: assert raw results passed through
  - [x] Test build_discovery_blocks with labeled initiatives: assert labels in output
  - [x] Test run_discovery integration: mock Bedrock, assert blocks contain labels
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.5 adds **semantic search**—LLM reasons over Jira and Confluence API results to rank by relevance and assign labels (Existing solution, Partial overlap, No known solution). Architecture: "Discovery & query done dynamically—LLM reasons over Jira/Confluence API results at request time. No pre-indexed embeddings or RAG pipeline."

**Story placement:** Fifth story in Epic 5. Depends on Stories 2.2 (Jira search), 2.3 (Confluence search), 2.4 (Block Kit response). Discovery flow already exists; this story adds LLM layer between search and block building.

**FRs covered:** FR3 (semantic search, rank by relevance), NFR1 (semantic search, not keyword-only).

**Critical constraint:** No vector store. LLM reasons over raw API results at request time. Latency must be acceptable—"Searching…" covers wait (NFR5: ack within 3s; long work in lazy listener).

### Implementation Approach (CRITICAL)

**Current flow (flows/discovery.py):**
1. search_jira_initiatives(query) → initiatives
2. search_confluence_kb(query) → kb_pages
3. build_discovery_blocks(initiatives, kb_pages) → blocks
4. Post blocks to Slack

**New flow:**
1. search_jira_initiatives(query) → initiatives
2. search_confluence_kb(query) → kb_pages
3. **rank_discovery_results(query, initiatives, kb_pages)** → (ranked_initiatives, ranked_kb_pages) with label per item
4. build_discovery_blocks(ranked_initiatives, ranked_kb_pages) → blocks (with labels)
5. Post blocks to Slack

**LLM prompt design:**
- Input: user query + list of initiatives (key, summary) + list of KB pages (title, excerpt)
- Output: JSON array with id (key or title), label (existing_solution | partial_overlap | no_known_solution), rank (1-based)
- Instructions: Rank by relevance to query; assign label based on how well result matches (existing=direct match, partial=related, none=weak match)

**Fallback:** If Bedrock invoke fails (credentials, throttling, timeout), return initiatives and kb_pages unchanged (no labels). Log error. User still gets results.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── config/
│   └── settings.py                  # MODIFY: add BEDROCK_MODEL_ID, AWS region
├── tools/
│   └── semantic_rank/
│       ├── __init__.py
│       └── ranker.py                # NEW: rank_discovery_results()
├── flows/
│   ├── discovery.py                 # MODIFY: call ranker before build_discovery_blocks
│   └── blocks/
│       └── discovery_result.py      # MODIFY: accept labeled items, display labels
├── requirements.txt                # MODIFY: ensure boto3 (already present)
└── tests/
    ├── tools/semantic_rank/
    │   └── test_ranker.py           # NEW
    └── flows/
        ├── test_discovery_flow.py   # MODIFY: test with mocked ranker
        └── blocks/
            └── test_discovery_result.py  # MODIFY: test labeled output
```

**Alignment with architecture.md:** tools/ for Jira/Confluence integrations; flows/ for orchestration. "Dynamic retrieval—LLM reasons over Jira/Confluence API results at request time." [Source: architecture.md#Data Architecture]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Bedrock** | boto3 client('bedrock-runtime'). invoke_model(modelId, body=JSON). Use Claude 3 Sonnet (e.g., anthropic.claude-3-sonnet-20240229-v1:0 or latest). |
| **Prompt** | System: "You rank discovery results. Output JSON: [{\"id\": \"AIPO-123\", \"label\": \"existing_solution\", \"rank\": 1}, ...]. Labels: existing_solution, partial_overlap, no_known_solution." User: query + serialized results. |
| **Output parsing** | Parse LLM response; map id back to initiatives/kb_pages; reorder by rank; attach label. Handle malformed JSON (fallback to pass-through). |
| **Fallback** | On any Bedrock error: return inputs unchanged. Log exception. Do not fail discovery. |
| **Audit** | audit_log(logger, "search", actor_id=..., status="started/completed/failed", message="Semantic rank...") |
| **Block Kit labels** | Per Story 2.4 AC: "each result is labeled as: Existing solution, Partial overlap, or No known solution". Display inline or in context block. |

### Architecture Compliance

- **Data Architecture:** "LLM reasons over Jira/Confluence API results at request time. No pre-indexed embeddings or RAG pipeline." [Source: architecture.md#Data Architecture]
- **Integrations:** "AgentCore/strands tools call these on demand." Semantic rank is a tool used by discovery flow. [Source: architecture.md#API & Communication Patterns]
- **Bolt listener rules:** ack within 3s; long work in lazy listener. Discovery already uses run_discovery_async. [Source: architecture.md#Communication Patterns]
- **Error handling:** Try/except at boundaries; fallback message. Semantic rank fallback = pass-through. [Source: architecture.md#Process Patterns]

### Library/Framework Requirements

- **boto3:** Already in project (venv). Use `boto3.client('bedrock-runtime')` for InvokeModel.
- **Bedrock InvokeModel:** body=JSON with anthropic_version, max_tokens, messages. Response: body.read() → parse content block.
- **Claude Messages API:** `{"anthropic_version": "bedrock-2023-05-31", "max_tokens": 2048, "messages": [{"role": "user", "content": "..."}]}`

### File Structure Requirements

- **Create:** tools/semantic_rank/__init__.py, tools/semantic_rank/ranker.py
- **Modify:** flows/discovery.py, flows/blocks/discovery_result.py, config/settings.py
- **Do NOT modify:** tools/jira/search_initiatives.py, tools/confluence/search_kb.py (keep as-is; they return raw results)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Mock Bedrock:** Use unittest.mock.patch on boto3.client or invoke_model. Return canned JSON for rank+label.
- **Test fallback:** Mock Bedrock to raise; assert run_discovery still posts results (without labels).
- **Test build_discovery_blocks:** Pass initiatives with label field; assert "Existing solution" or similar in block text.
- Ruff check and format.

### Previous Story Intelligence

**From Story 5.4 (Feedback on Linking):**
- build_discovery_blocks uses build_feedback_buttons_for_initiatives(initiatives). Initiatives need key, url. After ranking, ensure these fields preserved.
- flows/blocks/feedback_buttons.py: action_id format linking_feedback_{key}_{value}. Initiatives structure unchanged.

**From Story 2.4 (Discovery Results):**
- build_discovery_blocks: initiatives list of dicts with key, summary, status, url. kb_pages: title, url, excerpt.
- Block structure: section → context → divider → actions. Add label display per result.

**From Story 3.3 / tools/extraction:**
- extractor.py is stub for NL extraction (Bedrock). Same pattern: boto3 bedrock-runtime, invoke_model, parse response. Semantic rank is similar but different prompt/output.

### Latest Tech Information

**Amazon Bedrock Python (boto3):**
```python
import boto3
import json

client = boto3.client('bedrock-runtime')
body = json.dumps({
    "anthropic_version": "bedrock-2023-05-31",
    "max_tokens": 2048,
    "messages": [{"role": "user", "content": prompt}]
})
response = client.invoke_model(
    modelId="anthropic.claude-3-sonnet-20240229-v1:0",
    contentType="application/json",
    body=body
)
result = json.loads(response["body"].read())
# Extract content from result["content"][0]["text"]
```

**Model IDs:** anthropic.claude-3-sonnet-20240229-v1:0, anthropic.claude-3-5-sonnet-20241022-v2:0 (check AWS docs for latest).

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Architecture: "Dynamic retrieval—LLM reasons over Jira/Confluence API results at request time." [Source: architecture.md#Data Architecture]
- Epics: "Semantic search: LLM reasons over Jira/Confluence API results at request time; not keyword-only (FR3, NFR1, Architecture)." [Source: epics.md#Additional Requirements]

### References

- [Source: epics.md#Story 5.5 — Semantic Search (LLM Over Results)]
- [Source: architecture.md#Data Architecture — Dynamic retrieval, no vector store]
- [Source: architecture.md#API & Communication Patterns — Bedrock]
- [Source: flows/discovery.py — run_discovery orchestration]
- [Source: flows/blocks/discovery_result.py — build_discovery_blocks]
- [Source: tools/jira/search_initiatives.py — search_jira_initiatives]
- [Source: tools/confluence/search_kb.py — search_confluence_kb]
- [Source: tools/extraction/extractor.py — Bedrock stub pattern]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented semantic rank tool (tools/semantic_rank/ranker.py) using boto3 bedrock-runtime with Claude 3 Sonnet
- rank_discovery_results parses LLM JSON output, maps id to initiatives/kb_pages, reorders by rank, attaches label
- Fallback: on any Bedrock error, returns raw results unchanged (no labels); logs exception
- Integrated ranker into flows/discovery.py between search and build_discovery_blocks
- Extended build_discovery_blocks to display labels inline: "Existing solution", "Partial overlap", "No known solution"
- Added BEDROCK_MODEL_ID to config/settings.py; semantic_rank audit action to config/logging.py
- All 244 tests pass; ruff check and format pass
- **Code review (2026-02-22):** Fixed duplicate keys/titles data loss (ranker uses defaultdict for lookup); added input size limits (MAX_INITIATIVES_FOR_RANK=20, MAX_KB_PAGES_FOR_RANK=10); removed orphan test_kb_excerpt_truncated_to_200_chars; added malformed JSON fallback tests; standardized "Searching…" (Unicode ellipsis) across listeners.

### Change Log

- 2026-02-22: Story 5.5 implementation complete. Semantic rank tool, discovery integration, labeled blocks, config, tests.
- 2026-02-22: Code review fixes applied. Duplicate handling, input limits, orphan test removed, malformed JSON tests, progress indicator consistency.

### File List

- sidekick-slack-bot/tools/semantic_rank/__init__.py (NEW)
- sidekick-slack-bot/tools/semantic_rank/ranker.py (NEW)
- sidekick-slack-bot/tests/tools/semantic_rank/test_ranker.py (NEW)
- sidekick-slack-bot/flows/discovery.py (MODIFIED)
- sidekick-slack-bot/flows/blocks/discovery_result.py (MODIFIED)
- sidekick-slack-bot/config/settings.py (MODIFIED)
- sidekick-slack-bot/config/logging.py (MODIFIED)
- sidekick-slack-bot/requirements.txt (MODIFIED)
- sidekick-slack-bot/tests/flows/test_discovery_flow.py (MODIFIED)
- sidekick-slack-bot/tests/flows/blocks/test_discovery_result.py (MODIFIED)
- sidekick-slack-bot/listeners/commands/discovery.py (MODIFIED — code review)
- sidekick-slack-bot/listeners/views/discovery_view.py (MODIFIED — code review)
- sidekick-slack-bot/tests/listeners/commands/test_discovery_command.py (MODIFIED — code review)
- sidekick-slack-bot/tests/listeners/views/test_discovery_view.py (MODIFIED — code review)

### Senior Developer Review (AI)

**Reviewer:** ai-experience on 2026-02-22

**Findings:** 4 MEDIUM, 4 LOW. All MEDIUM issues fixed automatically.

| Severity | Issue | Resolution |
|----------|-------|------------|
| MEDIUM | Duplicate keys/titles caused silent data loss in ranker | Switched to `defaultdict(list)` lookup; all items preserved |
| MEDIUM | Orphan test `test_kb_excerpt_truncated_to_200_chars` | Removed — discovery_result does not display excerpts |
| MEDIUM | No input size guard for LLM prompt | Added MAX_INITIATIVES_FOR_RANK=20, MAX_KB_PAGES_FOR_RANK=10 |
| MEDIUM | Missing malformed JSON fallback test | Added `test_fallback_when_llm_returns_malformed_json` and `test_fallback_when_llm_returns_non_array_json` |
| LOW | Inconsistent "Searching…" vs "Searching..." | Standardized on Unicode ellipsis across all listeners |

**Outcome:** Approved. Story status → done. All 246 tests pass.
