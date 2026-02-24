# Story 2.2: Jira Initiatives Search Integration

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want the bot to search Jira AIPO initiatives for discovery queries,
so that users get relevant initiatives (FR1, FR2).

## Acceptance Criteria

1. **Given** the Jira client exists (Story 1.3) and has valid credentials
   **When** the discovery flow invokes search with user query text
   **Then** the bot calls Jira REST API (`/rest/api/3/search/jql`) to find matching AIPO initiatives

2. **And** results include: key, summary, status, links

3. **And** the bot uses semantic/dynamic retrieval (LLM reasons over API results per architecture; no vector store)

4. **And** results are ranked by relevance

5. **And** search is performed with bot service account (FR13)

## Tasks / Subtasks

- [x] Task 1: Add Jira configuration to settings and .env (AC: #1, #5)
  - [x] Add `JIRA_BASE_URL`, `JIRA_USER_EMAIL`, `JIRA_API_TOKEN` to `config/settings.py`
  - [x] Update `.env.example` with placeholder Jira credentials and comments
  - [x] Add `JIRA_PROJECT_KEY` setting (default: `AIPO`)

- [x] Task 2: Add `requests` dependency (AC: #1)
  - [x] Add `requests` to `requirements.txt`
  - [x] Verify import and basic usage

- [x] Task 3: Implement JiraClient with real REST API calls (AC: #1, #2, #5)
  - [x] Replace stub in `tools/jira/client.py` with real Jira REST client
  - [x] Use `/rest/api/3/search/jql` endpoint (legacy `/search` removed May 2025)
  - [x] Authenticate with bot service account (Basic Auth: email + API token)
  - [x] `search_initiatives(query: str)` performs JQL text search: `project = {JIRA_PROJECT_KEY} AND text ~ "{query}"`
  - [x] Parse response to return list of dicts with `key`, `summary`, `status`, `url`
  - [x] Handle `nextPageToken` pagination (return first page; max 20 results)
  - [x] Add error handling: HTTP errors, timeouts, auth failures
  - [x] Add structured audit logging (`action="search"`)

- [x] Task 4: Create `tools/jira/search_initiatives.py` search tool (AC: #1, #2, #4)
  - [x] Create search_jira_initiatives function that wraps JiraClient.search_initiatives
  - [x] Accept user query string, return list of initiative dicts
  - [x] Add relevance context: JQL `ORDER BY rank` for text relevance ordering
  - [x] Add audit logging

- [x] Task 5: Wire Jira search into discovery flow (AC: #1, #2, #3, #4)
  - [x] Update `flows/discovery.py` to import and call `search_jira_initiatives`
  - [x] Replace placeholder "Discovery results will appear here" with actual Jira search call
  - [x] Post search results as a temporary text summary (Block Kit formatting deferred to Story 2.4)
  - [x] Handle empty results: post "No matching AIPO initiatives found"
  - [x] Handle errors gracefully: post "Search failed — please try again"
  - [x] Preserve audit logging for search start/complete/fail

- [x] Task 6: Add tests (AC: all)
  - [x] Test JiraClient.search_initiatives with mocked HTTP responses (success, empty, error, auth failure, timeout)
  - [x] Test search_jira_initiatives tool wrapper
  - [x] Test flows/discovery.py integration with mocked Jira client
  - [x] Test config/settings.py loads Jira env vars
  - [x] Run pytest; all existing 61 tests pass + new tests
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 2 objective:** Users can ask questions in natural language and receive structured answers with links (existing/partial/none). Story 2.1 created the entry points (shortcut, slash command, @mention). This story (2.2) wires the first real data source — Jira AIPO initiatives.

**Story placement:** Second story in Epic 2. This story implements the **Jira search integration only** — it does NOT implement Confluence search (Story 2.3) or Block Kit result formatting with labels (Story 2.4). Results should be posted as simple text for now; the full Block Kit layout with existing/partial/none labels comes in Story 2.4.

**FRs covered:** FR1 (natural-language discovery → Jira search), FR2 (return initiatives with summaries and links), FR13 (bot service account), NFR1 (semantic search — JQL text search + future LLM reasoning).

**Critical constraint — Jira search only:** Do NOT implement Confluence KB search, Block Kit result cards with labels, or LLM-based re-ranking of results. Use JQL's built-in text relevance ranking (`ORDER BY rank`). The LLM reasoning over combined Jira + Confluence results will be orchestrated in Story 2.4 when all data sources are available.

**Critical constraint — New Jira REST API endpoint:** The legacy `/rest/api/3/search` endpoint was **removed from Jira Cloud on May 1, 2025**. You MUST use the new `/rest/api/3/search/jql` endpoint with `nextPageToken` pagination. Do NOT use `startAt`-based pagination.

**Critical constraint — No heavy libraries:** Use the `requests` library directly for HTTP calls. Do NOT add `atlassian-python-api`, `jira` (PyJira), or other high-level wrappers. The architecture specifies "Jira REST API" — direct HTTP calls give full control and minimal dependencies.

**Dynamic retrieval approach:** Per architecture, there is no vector store. Discovery queries work by: (1) calling Jira REST API with JQL text matching, (2) later (Story 2.4) the LLM reasons over these raw results to rank, categorize (existing/partial/none), and compose the response. For this story, return the raw structured results from Jira and let the flow post a basic text summary.

### Project Structure Notes

**Target changes (from architecture.md):**

```
sidekick-slack-bot/
├── .env.example                       # MODIFY: add Jira credentials
├── requirements.txt                   # MODIFY: add requests
├── config/
│   └── settings.py                    # MODIFY: add JIRA_BASE_URL, JIRA_USER_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY
├── tools/
│   └── jira/
│       ├── client.py                  # MODIFY: replace stub with real REST client
│       └── search_initiatives.py      # NEW: search_jira_initiatives tool function
├── flows/
│   └── discovery.py                   # MODIFY: wire Jira search, replace placeholder
└── tests/
    └── tools/
        └── jira/
            ├── test_jira_client.py    # NEW or MODIFY: real client tests with mocked HTTP
            └── test_search_initiatives.py  # NEW: tool function tests
    └── flows/
        └── test_discovery_flow.py     # MODIFY: add Jira integration tests
```

**Alignment with architecture.md:** Architecture specifies `tools/jira/search_initiatives.py` as a separate tool file and `tools/jira/client.py` as the REST client. This matches. Do NOT create `tools/confluence/search_kb.py` (Story 2.3) or Block Kit templates (Story 2.4).

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Jira REST endpoint** | `GET /rest/api/3/search/jql?jql=<url-encoded>&maxResults=20&fields=key,summary,status` |
| **Authentication** | Basic Auth: base64(`{JIRA_USER_EMAIL}:{JIRA_API_TOKEN}`) — bot service account |
| **JQL query** | `project = AIPO AND text ~ "{sanitized_query}" ORDER BY rank` |
| **Response parsing** | Extract `key`, `fields.summary`, `fields.status.name`, construct browse URL from `key` |
| **Browse URL** | `{JIRA_BASE_URL}/browse/{key}` |
| **Pagination** | Use `nextPageToken` (NOT `startAt`); return first page only (max 20) |
| **Error handling** | HTTP 401 → auth error; 400 → bad JQL; 5xx → server error; timeout → 10s default |
| **Config env vars** | `JIRA_BASE_URL`, `JIRA_USER_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` (default AIPO) |
| **Logging** | Use `get_logger(__name__)`; `audit_log(action="search")` for Jira API calls |
| **Naming** | snake_case functions, CapWords classes (PEP 8) |
| **JQL sanitization** | Escape special JQL characters in user query: `\` `"` `'` |

### Architecture Compliance

- **Tool structure:** `tools/jira/client.py` = REST client, `tools/jira/search_initiatives.py` = tool function callable by strands. [Source: architecture.md#Complete Project Directory Structure]
- **Bot service account:** Single Atlassian API token; all users share the bot's view. [Source: architecture.md#Authentication & Security]
- **Dynamic retrieval:** No vector store; JQL text search with relevance ranking; LLM reasoning deferred to Story 2.4. [Source: architecture.md#Data Architecture]
- **Listener → flow → tool:** Listeners call `flows/discovery.py` → which calls `tools/jira/search_initiatives.py` → which uses `tools/jira/client.py`. [Source: architecture.md#Component Boundaries]
- **Structured logging:** Use structlog with audit_log for search actions. [Source: architecture.md#Format Patterns]
- **Ack within 3s:** Already handled in Story 2.1 listeners; this story's work happens in the async/background thread. [Source: architecture.md#Communication Patterns]
- **Error handling:** Try/except at tool boundaries; log full traceback; flow posts fallback message. [Source: architecture.md#Process Patterns]
- **PEP 8:** snake_case, CapWords. [Source: architecture.md#Naming Patterns]
- **Ruff:** line-length=125, quote-style="double". [Source: pyproject.toml]

### Library/Framework Requirements

- **requests** — NEW dependency. Use for direct Jira REST API HTTP calls. Latest stable version (add to `requirements.txt`). Use `requests.Session` for connection pooling and default headers.
- **slack-bolt==1.27.0** — Already in requirements.txt. No changes needed.
- **structlog==25.5.0** — Already in requirements.txt. Used via `config.logging.get_logger()` and `audit_log()`.
- **python-dotenv==1.0.1** — Already in requirements.txt. Used for loading `.env` in `config/settings.py`.
- **Do NOT add:** `atlassian-python-api`, `jira` (PyJira), `boto3`, `strands-agents`. Keep dependencies minimal.

### File Structure Requirements

- **Create:** `tools/jira/search_initiatives.py`, `tests/tools/jira/test_search_initiatives.py`
- **Modify:** `tools/jira/client.py`, `tools/jira/__init__.py`, `flows/discovery.py`, `config/settings.py`, `.env.example`, `requirements.txt`
- **May modify:** `tests/tools/test_jira_client.py` (add real client tests), `tests/flows/test_discovery_flow.py` (add Jira integration)
- **Do NOT create:** `tools/confluence/search_kb.py`, Block Kit templates, `tools/agentcore/`, any LLM/Bedrock integration
- **Do NOT modify:** `listeners/` (entry points unchanged), `app.py`, `config/logging.py`

### Testing Requirements

- Run `pytest .` before marking done. All existing 61 tests must pass + new tests.
- **Test JiraClient.search_initiatives:**
  - Mock HTTP response (success with multiple results) → verify parsed output contains `key`, `summary`, `status`, `url`
  - Mock empty response → verify returns empty list
  - Mock HTTP 401 → verify raises or returns empty with error logged
  - Mock HTTP 400 (bad JQL) → verify error handling
  - Mock timeout → verify error handling
  - Verify JQL contains sanitized query and `project = AIPO`
  - Verify Basic Auth header is correctly set
- **Test search_jira_initiatives tool:**
  - Mock JiraClient → verify tool calls client correctly
  - Verify audit logging on search
- **Test flows/discovery.py:**
  - Mock search_jira_initiatives → verify flow calls search and posts results
  - Mock search returning empty → verify "No matching" message
  - Mock search raising error → verify fallback error message
- **Test config/settings.py:** Verify Jira env vars load with defaults
- Run ruff check and format.

### Previous Story Intelligence

**From Story 2.1 (Discovery Flow Entry Points) — DONE:**

- `flows/discovery.py` has `run_discovery(query, user_id, channel_id, thread_ts, say, client)` and `run_discovery_async()` wrapper.
- Flow currently posts placeholder "Discovery results will appear here" — replace with actual Jira search.
- All three entry points (shortcut, command, @mention) call `run_discovery_async()` which runs in a background thread.
- Flow receives `client: WebClient` for posting messages and `say` as fallback.
- `audit_log(logger, "search", ...)` already called at start/complete/fail.
- 61 tests pass (36 from Epic 1 + 25 from Story 2.1). Test isolation via `conftest.py`.

**From Story 1.3 (Client Stubs):**

- `tools/jira/client.py` has `JiraClient` with `search_initiatives(query)` returning `[]`.
- `tools/__init__.py` re-exports `JiraClient` and `ConfluenceClient`.
- Client class is instantiated without args — will need to accept config (base_url, email, token).

**From Story 1.4 (Structured Logging):**

- `config/logging.py` provides `get_logger(name)` and `audit_log(logger, action, ...)`.
- Valid audit actions: `ticket_create`, `slack_send`, `search`, `nl_extraction`, `error`.
- Use `action="search"` for Jira API calls.
- All listeners use `logger.exception()` for error handling.
- Note: `config/logging.py` line 124 has a typo: `_VALID_AUDIT_ACTORS` should be `_VALID_AUDIT_ACTIONS`. Be aware but do not fix unless it causes failures.

**Key patterns established:**

- Listener files export a callback function; `__init__.py` has `register(app)` that wires it.
- Error handling: try/except at boundary; `logger.exception()`; fallback user message.
- Import order: stdlib → third-party → local.
- Ruff: line-length=125, quote-style="double".
- `run_discovery_async` spawns daemon thread; tests mock it to avoid leaks.

### Latest Tech Information

**Jira Cloud REST API — Search Endpoint (2025-2026):**

- **CRITICAL:** The legacy `/rest/api/3/search` (GET and POST) was **fully removed** from Jira Cloud on May 1, 2025.
- **Use:** `GET /rest/api/3/search/jql?jql={url-encoded-jql}&maxResults=20&fields=key,summary,status`
- **Pagination:** Uses `nextPageToken` parameter, NOT `startAt`. Response includes `nextPageToken` if more pages exist.
- **Authentication:** Basic Auth with email and API token: `Authorization: Basic base64(email:token)`
- **JQL text search:** `text ~ "query"` searches summary + description + comments. Supports `ORDER BY rank` for relevance ordering.
- **Fields parameter:** Comma-separated field names to include in response (e.g., `key,summary,status`).
- **Rate limits:** Jira Cloud has rate limits; implement retry with backoff for 429 responses.

**Python requests library:**

- Use `requests.Session()` for connection pooling and persistent headers.
- Set `timeout=10` on all requests to prevent hanging.
- Check `response.raise_for_status()` for HTTP error detection.
- Use `urllib.parse.quote()` for JQL URL encoding.

**JQL special characters to escape:**

- Reserved characters in JQL values: `+ - & | ! ( ) { } [ ] ^ ~ * ? \ : " '`
- Wrap user query in quotes and escape internal quotes: `text ~ "user's \"query\""`

### Project Context Reference

- No project-context.md found in repo. Rely on architecture.md, epics.md, PRD, UX spec.

### References

- [Source: epics.md#Story 2.2 — Jira Initiatives Search Integration]
- [Source: architecture.md#Data Architecture — dynamic retrieval, no vector store]
- [Source: architecture.md#Authentication & Security — bot service account, Atlassian API token]
- [Source: architecture.md#Complete Project Directory Structure — tools/jira/client.py, tools/jira/search_initiatives.py]
- [Source: architecture.md#Component Boundaries — tools/ stateless, flows/ orchestration]
- [Source: architecture.md#Format Patterns — CloudWatch structured logging, audit keys]
- [Source: architecture.md#Communication Patterns — ack within 3s, lazy listeners]
- [Source: PRD#7.1 — Discovery & Query Flow requirements]
- [Source: PRD#6 — Jira AIPO is system of record]
- [Source: UX spec#Discovery & Query Flow — "Searching..." indicator, result labels]
- [Source: 2-1-discovery-flow-entry-points.md — flows/discovery.py stub, patterns, test count]
- [Source: Jira REST API docs — /rest/api/3/search/jql endpoint, nextPageToken pagination]

---

**Ultimate context engine analysis completed** — comprehensive developer guide created. Status set to ready-for-dev.

## Dev Agent Record

### Agent Model Used

Composer (Cursor)

### Debug Log References

### Completion Notes List

- Implemented Jira initiatives search using `/rest/api/3/search/jql` endpoint (legacy search removed May 2025).
- JiraClient uses `requests.Session` with Basic Auth; JQL sanitization for `\` `"` `'`.
- Discovery flow posts text summary with key, summary, status, and browse links; Block Kit deferred to Story 2.4.
- 77 tests pass (16 new tests for Jira client, search tool, discovery integration, config).
- Ruff check and format pass.
- **Code review fixes (2026-02-18):** HTTP errors/timeouts now raise (flow posts "Search failed"); 429 retry with backoff; shared JiraClient; 5xx test; JIRA_PROJECT_KEY default test. 79 tests pass.

### File List

- sidekick-slack-bot/config/settings.py (modified)
- sidekick-slack-bot/.env.example (modified)
- sidekick-slack-bot/requirements.txt (modified)
- sidekick-slack-bot/tools/jira/client.py (modified)
- sidekick-slack-bot/tools/jira/search_initiatives.py (new)
- sidekick-slack-bot/tools/jira/__init__.py (modified)
- sidekick-slack-bot/flows/discovery.py (modified)
- sidekick-slack-bot/tests/tools/test_jira_client.py (modified)
- sidekick-slack-bot/tests/tools/test_search_initiatives.py (new)
- sidekick-slack-bot/tests/flows/test_discovery_flow.py (modified)
- sidekick-slack-bot/tests/config/test_settings.py (modified)

### Change Log

- 2026-02-18: Jira initiatives search integration implemented — config, JiraClient REST client, search tool, discovery flow wiring, tests.
- 2026-02-18: Code review fixes — raise on HTTP errors (correct user message), 429 retry, shared client, tests.
