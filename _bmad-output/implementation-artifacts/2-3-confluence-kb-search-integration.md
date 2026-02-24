# Story 2.3: Confluence KB Search Integration

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want the bot to search Confluence (RDKB KB folder) for discovery queries,
So that users get relevant documentation links (FR1, FR2).

## Acceptance Criteria

1. **Given** the Confluence client exists (Story 1.3) and has valid credentials
   **When** the discovery flow invokes search with user query text
   **Then** the bot calls Confluence REST API to search the primary KB folder

2. **And** results include: page title, link, excerpt

3. **And** search uses bot service account

4. **And** results are combined with Jira results for ranking

## Tasks / Subtasks

- [x] Task 1: Add Confluence configuration to settings and .env (AC: #1, #3)
  - [x] Add `CONFLUENCE_BASE_URL`, `CONFLUENCE_USER_EMAIL`, `CONFLUENCE_API_TOKEN`, `CONFLUENCE_SPACE_KEY` to `config/settings.py`
  - [x] Update `.env.example` with Confluence credentials and comments
  - [x] Reuse Jira credentials pattern: same Atlassian API token can work for both (optional: single ATLASSIAN_* if same instance)

- [x] Task 2: Implement ConfluenceClient with real REST API calls (AC: #1, #2, #3)
  - [x] Replace stub in `tools/confluence/client.py` with real Confluence REST client
  - [x] Use `/wiki/rest/api/content/search?cql=...` endpoint (Confluence Cloud REST API)
  - [x] Authenticate with bot service account (Basic Auth: email + API token)
  - [x] `search_kb(query: str)` performs CQL text search: `space = "{CONFLUENCE_SPACE_KEY}" AND text ~ "{query}"`
  - [x] Parse response to return list of dicts with `title`, `url`, `excerpt`
  - [x] Limit results (e.g., 20); handle pagination if needed
  - [x] Add error handling: HTTP errors, timeouts, auth failures
  - [x] Add structured audit logging (`action="search"`)

- [x] Task 3: Create `tools/confluence/search_kb.py` search tool (AC: #1, #2, #4)
  - [x] Create `search_confluence_kb` function that wraps ConfluenceClient.search_kb
  - [x] Accept user query string, return list of KB page dicts
  - [x] Add audit logging

- [x] Task 4: Wire Confluence search into discovery flow (AC: #1, #2, #4)
  - [x] Update `flows/discovery.py` to import and call `search_confluence_kb`
  - [x] Call both Jira and Confluence search; combine results
  - [x] Extend `_format_results_as_text` to include KB results (title, link, excerpt) or merge format
  - [x] Handle empty KB results gracefully
  - [x] Preserve audit logging for both search types

- [x] Task 5: Add tests (AC: all)
  - [x] Test ConfluenceClient.search_kb with mocked HTTP responses
  - [x] Test search_confluence_kb tool wrapper
  - [x] Test flows/discovery.py integration with mocked Confluence client
  - [x] Run pytest; all existing tests pass + new tests
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 2 objective:** Users can ask questions in natural language and receive structured answers with links (existing/partial/none). Story 2.1 created entry points; Story 2.2 wired Jira search. This story wires the second data source — Confluence KB.

**Story placement:** Third story in Epic 2. Story 2.2 already returns Jira initiatives. This story adds Confluence KB search and combines both result sets. Block Kit formatting with existing/partial/none labels remains in Story 2.4.

**FRs covered:** FR1 (natural-language discovery → Confluence search), FR2 (return docs with links), FR13 (bot service account).

**Critical constraint:** Do NOT implement Block Kit result cards with labels (Story 2.4) or LLM-based re-ranking. Results should be combined and posted as text for now. The flow should call both Jira and Confluence, merge results, and post a combined text summary. LLM reasoning over combined results is deferred to Story 2.4.

**Critical constraint — Reuse Jira pattern:** Match the Jira implementation pattern: `requests` library, direct REST calls, no `atlassian-python-api` or high-level wrappers. ConfluenceClient should mirror JiraClient structure (shared client, Basic Auth, error handling, audit logging).

### Project Structure Notes

**Target changes (from architecture.md and Story 2.2 patterns):**

```
sidekick-slack-bot/
├── .env.example                       # MODIFY: add Confluence credentials
├── config/
│   └── settings.py                    # MODIFY: add CONFLUENCE_BASE_URL, CONFLUENCE_USER_EMAIL, CONFLUENCE_API_TOKEN, CONFLUENCE_SPACE_KEY
├── tools/
│   └── confluence/
│       ├── client.py                  # MODIFY: replace stub with real REST client
│       └── search_kb.py               # NEW: search_confluence_kb tool function
├── flows/
│   └── discovery.py                   # MODIFY: wire Confluence search, combine Jira + KB results
└── tests/
    └── tools/
        └── confluence/
            ├── test_confluence_client.py   # NEW or MODIFY: real client tests with mocked HTTP
            └── test_search_kb.py           # NEW: tool function tests
    └── flows/
        └── test_discovery_flow.py          # MODIFY: add Confluence integration tests
```

**Alignment with architecture.md:** Architecture specifies `tools/confluence/search_kb.py` and `tools/confluence/client.py`. Discovery flow orchestration in `flows/discovery.py` calls both Jira and Confluence tools. Do NOT create Block Kit templates (Story 2.4).

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Confluence search endpoint** | `GET /wiki/rest/api/content/search?cql={url-encoded-cql}&limit=20` |
| **Base URL** | `CONFLUENCE_BASE_URL` (e.g., `https://your-domain.atlassian.net/wiki`) — often `{JIRA_BASE_URL}/wiki` |
| **Authentication** | Basic Auth: base64(`{email}:{API_TOKEN}`) — same Atlassian token as Jira if same instance |
| **CQL query** | `space = "{CONFLUENCE_SPACE_KEY}" AND text ~ "{sanitized_query}"` for RDKB KB folder |
| **CQL text search** | `text ~ "query"` uses Lucene; supports phrases, wildcards; case insensitive |
| **Space key** | `CONFLUENCE_SPACE_KEY` — RDKB per PRD (configurable for different KB folders) |
| **Response parsing** | Extract `title`, `_links.web` or `_links.self` for URL, `excerpt` or `body.storage` snippet |
| **Excerpt** | Use `expand=excerpt` or parse `body.storage` (limited to 50 results if expanded) — prefer excerpt for performance |
| **Error handling** | HTTP 401 → auth error; 400 → bad CQL; 5xx → server error; timeout → 10s default |
| **Config env vars** | `CONFLUENCE_BASE_URL`, `CONFLUENCE_USER_EMAIL`, `CONFLUENCE_API_TOKEN`, `CONFLUENCE_SPACE_KEY` |
| **Logging** | Use `get_logger(__name__)`; `audit_log(action="search")` for Confluence API calls |
| **Naming** | snake_case functions, CapWords classes (PEP 8) |
| **CQL sanitization** | Escape special CQL/Lucene characters in user query |

### Architecture Compliance

- **Tool structure:** `tools/confluence/client.py` = REST client, `tools/confluence/search_kb.py` = tool function. [Source: architecture.md#Complete Project Directory Structure]
- **Bot service account:** Single Atlassian API token; bot interacts with Confluence, not the user. [Source: architecture.md#Authentication & Security]
- **Dynamic retrieval:** No vector store; CQL text search; LLM reasoning deferred to Story 2.4. [Source: architecture.md#Data Architecture]
- **Listener → flow → tool:** Flow calls `search_confluence_kb` alongside `search_jira_initiatives`. [Source: architecture.md#Component Boundaries]
- **Structured logging:** Use structlog with audit_log for search actions. [Source: architecture.md#Format Patterns]
- **Ack within 3s:** Already handled in Story 2.1; work happens in async/background thread. [Source: architecture.md#Communication Patterns]

### Library/Framework Requirements

- **requests** — Already in requirements.txt (Story 2.2). Use for Confluence REST API. Same patterns: `requests.Session`, `timeout=10`, `raise_for_status()`.
- **Do NOT add:** `atlassian-python-api`, `confluence-rest-api` wrappers. Direct HTTP calls per architecture.

### File Structure Requirements

- **Create:** `tools/confluence/search_kb.py`, `tests/tools/confluence/test_confluence_client.py`, `tests/tools/confluence/test_search_kb.py`
- **Modify:** `tools/confluence/client.py`, `tools/confluence/__init__.py`, `flows/discovery.py`, `config/settings.py`, `.env.example`
- **May modify:** `tests/flows/test_discovery_flow.py`
- **Do NOT create:** Block Kit templates, `tools/agentcore/`, LLM integration
- **Do NOT modify:** `listeners/` (unchanged), `app.py`, Jira tools (except flow integration)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass + new tests.
- **Test ConfluenceClient.search_kb:**
  - Mock HTTP response (success with results) → verify parsed output contains `title`, `url`, `excerpt`
  - Mock empty response → verify returns empty list
  - Mock HTTP 401, 400, 5xx, timeout → verify error handling
  - Verify CQL contains space filter and text clause
  - Verify Basic Auth header
- **Test search_confluence_kb tool:** Mock ConfluenceClient, verify audit logging
- **Test flows/discovery.py:**
  - Mock both Jira and Confluence → verify flow calls both and posts combined results
  - Mock Confluence empty → verify Jira-only results still work
  - Mock Confluence error → verify graceful degradation (e.g., post Jira results only or fallback)

### Previous Story Intelligence

**From Story 2.2 (Jira Initiatives Search Integration) — DONE:**

- `flows/discovery.py` calls `search_jira_initiatives` and posts text. Add `search_confluence_kb` call and merge results.
- Flow has `_format_results_as_text(initiatives)` — extend or add `_format_kb_results` and combine, or create unified format for initiatives + KB pages.
- JiraClient uses `requests.Session`, Basic Auth, shared client pattern (`_get_client()`). ConfluenceClient should mirror this.
- Audit logging: `audit_log(logger, "search", ...)` at start/complete/fail. Add Confluence-specific or combined audit.
- Config: `config/settings.py` has JIRA_*; add CONFLUENCE_* following same pattern.
- `.env.example` format: add Confluence vars with comments.
- Tests: 79 tests pass (Story 2.2 completion). Add Confluence tests; mock both tools in flow tests.
- **Critical:** Discovery flow currently only shows Jira results. This story adds KB results. Combined format: e.g., "Initiatives: ... / Docs: ..." or interleaved by relevance. Keep simple text for Story 2.4 Block Kit.

**From Story 1.3 (Client Stubs):**

- `tools/confluence/client.py` has `ConfluenceClient` stub with `search_kb(query)` returning `[]`. Replace with real implementation.
- `tools/__init__.py` re-exports `ConfluenceClient`.

### Latest Tech Information

**Confluence Cloud REST API — Content Search:**

- **Endpoint:** `GET {CONFLUENCE_BASE_URL}/rest/api/content/search?cql={cql}&limit=20`
- **CQL text search:** `text ~ "query"` — Lucene-based; case insensitive; supports phrases, wildcards.
- **Space filter:** `space = "RDKB"` (or configurable key) to restrict to KB folder.
- **Full CQL:** `space = "RDKB" AND text ~ "user query"`
- **Authentication:** Basic Auth with email + API token (same as Jira for Atlassian Cloud).
- **Response:** JSON with `results` array. Each result: `title`, `_links.web` (browse URL), `body.storage` or `excerpt` (if expanded). Use `expand=excerpt` for snippet; avoid `body.storage` to avoid 50-result limit.
- **Pagination:** `start` parameter for offset; `limit` for page size.
- **Rate limits:** Confluence Cloud has rate limits; implement retry for 429.

**Python requests:**

- Same patterns as JiraClient: `Session`, `timeout=10`, `raise_for_status()`, `urllib.parse.quote` for CQL encoding.

### Project Context Reference

- No project-context.md found. Rely on architecture.md, epics.md, PRD.

### References

- [Source: epics.md#Story 2.3 — Confluence KB Search Integration]
- [Source: architecture.md#Data Architecture — dynamic retrieval, no vector store]
- [Source: architecture.md#Authentication & Security — bot service account, Atlassian API token]
- [Source: architecture.md#Complete Project Directory Structure — tools/confluence/client.py, tools/confluence/search_kb.py]
- [Source: PRD — KB primary folder: Confluence RDKB space]
- [Source: 2-2-jira-initiatives-search-integration.md — Jira patterns, discovery flow, config, tests]
- [Source: Confluence REST API — /rest/api/content/search, CQL]

## Dev Agent Record

### Agent Model Used

Composer (Cursor)

### Debug Log References

### Completion Notes List

- Implemented Confluence KB search integration per acceptance criteria. ConfluenceClient mirrors JiraClient patterns: requests Session, Basic Auth, CQL text search, audit logging. Discovery flow calls both Jira and Confluence search, combines results into "Initiatives" and "Docs" sections. Graceful degradation when Confluence fails (Jira-only results). 94 tests pass; ruff check and format pass.
- **Code review (2026-02-19):** CQL sanitization extended to escape all Lucene metacharacters (security); _links.self fallback now builds browse URL from content id; EXCERPT_MAX_LEN constant; audit_log verification test; dict excerpt test; empty-credentials test; 99 tests pass.

### Change Log

- Confluence KB Search Integration — config, ConfluenceClient, search_kb tool, discovery flow wiring, tests (2026-02-19)
- Code review fixes: CQL sanitization, _links.self browse URL fallback, tests for audit_log/dict excerpt/empty creds (2026-02-19)

### File List

- sidekick-slack-bot/config/settings.py (modified)
- sidekick-slack-bot/.env.example (modified)
- sidekick-slack-bot/tools/confluence/client.py (modified)
- sidekick-slack-bot/tools/confluence/search_kb.py (new)
- sidekick-slack-bot/tools/confluence/__init__.py (modified)
- sidekick-slack-bot/flows/discovery.py (modified)
- sidekick-slack-bot/tests/tools/test_confluence_client.py (modified)
- sidekick-slack-bot/tests/tools/test_search_kb.py (new)
- sidekick-slack-bot/tests/flows/test_discovery_flow.py (modified)
- sidekick-slack-bot/tests/config/test_settings.py (modified)
