# Story 1.3: Add Jira and Confluence Client Stubs

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want Jira and Confluence REST client stubs under `tools/`,
So that I can wire real integrations in later stories.

## Acceptance Criteria

1. **Given** the project structure exists (Story 1.2)
**When** I add `tools/jira/client.py` and `tools/confluence/client.py` with minimal stubs
**Then** each client has a placeholder method (e.g., `search_initiatives`, `search_kb`) that returns empty or mock data
2. **And** they follow naming conventions (snake_case, CapWords for classes)
3. **And** imports resolve without errors

## Tasks / Subtasks

- [x] Task 1: Add Jira client stub (AC: #1, #2)
  - [x] Create `tools/jira/` with `__init__.py`
  - [x] Create `tools/jira/client.py` with `JiraClient` class
  - [x] Add `search_initiatives(query: str)` method returning empty list or mock data
  - [x] Follow PEP 8: snake_case methods, CapWords for class
- [x] Task 2: Add Confluence client stub (AC: #1, #2)
  - [x] Create `tools/confluence/` with `__init__.py`
  - [x] Create `tools/confluence/client.py` with `ConfluenceClient` class
  - [x] Add `search_kb(query: str)` method returning empty list or mock data
  - [x] Follow PEP 8: snake_case methods, CapWords for class
- [x] Task 3: Verify imports and structure (AC: #3)
  - [x] Ensure `from tools.jira.client import JiraClient` and `from tools.confluence.client import ConfluenceClient` resolve
  - [x] Run pytest; all tests pass
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 1 objective:** Establish bot foundation—Bolt runs, receives Slack events, has skeleton tools and logging. Enables all subsequent epics (Discovery, New Initiative, Status notifications).

**Story placement:** Third story. Story 1.1 created Bolt scaffold; Story 1.2 added config/, tools/, flows/ skeleton. This story adds Jira and Confluence client STUBS only—no real API calls, no new dependencies. Story 2.2 will wire real Jira search; Story 2.3 will wire real Confluence search.

**Critical constraint:** STUBS ONLY. Methods return empty `[]` or `{}` or minimal mock data. Do NOT add atlassian-python-api or any Jira/Confluence SDK—that comes when wiring real integrations in Epic 2. Do NOT add ATLASSIAN_* env vars to config—defer to Story 2.2/2.3. This story is purely structural: create the client modules with placeholder methods so imports and structure exist for later wiring.

**Previous story (1.2) outcome:** config/, tools/__init__.py, flows/ exist. tools/ has only __init__.py—no jira/ or confluence/ subdirs yet. config/settings.py loads SLACK_BOT_TOKEN, SLACK_APP_TOKEN. Code review (2026-02-18) wired app.py to config.settings; added tests/config/test_settings.py.

### Project Structure Notes

**Target structure (from architecture.md) - add only what this story requires:**

```
sidekick-slack-bot/tools/
├── __init__.py           # EXISTING
├── jira/                 # NEW this story
│   ├── __init__.py       # Export JiraClient
│   └── client.py         # JiraClient with search_initiatives stub
└── confluence/           # NEW this story
    ├── __init__.py       # Export ConfluenceClient
    └── client.py         # ConfluenceClient with search_kb stub
```

**Alignment:** Architecture specifies tools/jira/client.py and tools/confluence/client.py. Do NOT add tools/jira/search_initiatives.py, create_ticket.py, tools/confluence/search_kb.py, or tools/agentcore/—those are Epic 2+ stories.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **JiraClient** | Class in tools/jira/client.py; method `search_initiatives(query: str) -> list` returning `[]` or `[{"key": "...", "summary": "..."}]` mock |
| **ConfluenceClient** | Class in tools/confluence/client.py; method `search_kb(query: str) -> list` returning `[]` or `[{"title": "...", "link": "..."}]` mock |
| **Naming** | snake_case for methods/vars; CapWords for classes (PEP 8) |
| **No new deps** | Do NOT add atlassian-python-api or requests—stubs use pure Python |
| **Imports** | tools/jira/__init__.py and tools/confluence/__init__.py export client classes |

**Ruff:** line-length=125, quote-style="double". [Source: architecture.md, pyproject.toml]

### Architecture Compliance

- **tools/ boundaries:** Jira/Confluence integrations; stateless; used by strands/AgentCore. [Source: architecture.md#Component Boundaries]
- **Structure:** tools/jira/client.py, tools/confluence/client.py per architecture.md#Project Structure & Boundaries
- **Naming:** search_initiatives, search_kb align with tool names search_jira_initiatives, search_confluence_kb (Story 2.2, 2.3 will wrap these)
- **PEP 8:** snake_case, CapWords. [Source: architecture.md#Naming Patterns]
- **Auth:** Bot service account for Atlassian—defer to Epic 2; stubs need no credentials

### Library/Framework Requirements

- **No new dependencies.** Stubs return mock/empty data with pure Python. atlassian-python-api will be added when implementing Story 2.2/2.3.
- **slack-bolt, python-dotenv, pytest, ruff:** Unchanged. Do not modify requirements.txt.

### File Structure Requirements

- **Create:** tools/jira/__init__.py, tools/jira/client.py; tools/confluence/__init__.py, tools/confluence/client.py
- **Do NOT create:** tools/jira/search_initiatives.py, create_ticket.py, webhook_handler.py; tools/confluence/search_kb.py; tools/agentcore/
- **Do NOT modify:** config/, listeners/, app.py, flows/—only add under tools/

### Previous Story Intelligence (1.2)

**Key learnings:**
- Project lives at sidekick-slack-bot/; run commands from project root
- tools/ currently has __init__.py only—comment says "clients in Story 1.3"
- config/settings.py uses python-dotenv; SLACK_BOT_TOKEN, SLACK_APP_TOKEN
- Code review 1.2: E402 import order (stdlib→third-party→local); app.py imports config.settings
- Ruff: line-length=125, quote-style="double"
- tests/config/test_settings.py exists for config coverage

**Apply to 1.3:** When adding tools/jira and tools/confluence, use same __init__.py pattern—export the client class. Ensure no circular imports (clients do not import app or listeners). tools/ is independent of config for now—stubs need no env vars.

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- Add tests/tools/ with test_jira_client.py and test_confluence_client.py: verify clients instantiate, methods return expected shape (list), no errors. Minimal assertions—stubs return empty/mock.
- Run ruff check and format.

### References

- [Source: epics.md#Story 1.3]
- [Source: architecture.md#Project Structure & Boundaries, Naming Patterns, Component Boundaries]
- [Source: architecture.md#Complete Project Directory Structure]
- [Source: 1-2-add-project-structure-and-config-skeleton.md#Dev Notes, Completion Notes]

---

**Ultimate context engine analysis completed** — comprehensive developer guide created. Status set to ready-for-dev.

## Dev Agent Record

### Agent Model Used

Composer (dev-story workflow)

### Debug Log References

### Completion Notes List

- Added `tools/jira/` and `tools/confluence/` with client stubs. `JiraClient.search_initiatives(query)` and `ConfluenceClient.search_kb(query)` return `[]`. No new dependencies; pure Python stubs for later wiring in Story 2.2/2.3. Tests in `tests/tools/test_jira_client.py` and `tests/tools/test_confluence_client.py` verify instantiation and return shape. Ruff check and format pass.
- **Code review (2026-02-18):** Fixed tools/__init__.py to re-export JiraClient and ConfluenceClient; fixed vacuously true mock shape tests (subclass injection); added None query guards; strengthened isinstance assertions; added list[dict] return types; tools/jira docstring Story 2.2 reference.

### File List

- sidekick-slack-bot/tools/__init__.py
- sidekick-slack-bot/tools/jira/__init__.py
- sidekick-slack-bot/tools/jira/client.py
- sidekick-slack-bot/tools/confluence/__init__.py
- sidekick-slack-bot/tools/confluence/client.py
- sidekick-slack-bot/tests/tools/__init__.py
- sidekick-slack-bot/tests/tools/test_jira_client.py
- sidekick-slack-bot/tests/tools/test_confluence_client.py

## Change Log

- 2026-02-18: Story 1.3 complete. Added Jira and Confluence client stubs; tests pass; ruff check and format pass.
- 2026-02-18: Code review fixes. tools/__init__.py re-exports clients; mock shape tests use subclass injection; None query guards; stronger assertions; 25 tests pass.
