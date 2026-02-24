# Story 2.1: Discovery Flow Entry Points

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to trigger discovery via shortcut, slash command, or @mention,
so that I can ask questions from anywhere in Slack.

## Acceptance Criteria

1. **Given** the bot is installed in the workspace
   **When** I use a global shortcut (e.g., "Discover")
   **Then** the bot opens a modal with a text input for my query, acknowledges within 3s, and upon submission posts "Searching..." in an appropriate channel or DM

2. **Given** the bot is installed in the workspace
   **When** I use a slash command (e.g., `/discover <query>`)
   **Then** the bot acknowledges immediately (ack within 3s) with an ephemeral "Searching..." message
   **And** the user's command text is captured as the query

3. **Given** the bot is installed in the workspace
   **When** I @mention the bot in a channel or DM with a question
   **Then** the bot posts "Searching..." in the message thread
   **And** the user's message text (minus the @mention) is captured as the query

4. **And** thread_ts is used for multi-turn context across all entry points

5. **And** the handler defers long work to a lazy listener or background thread (not blocking the ack response)

6. **And** all entry points route to a shared discovery flow stub (`flows/discovery.py`) that accepts the query text, user ID, and thread context

## Tasks / Subtasks

- [x] Task 1: Update manifest.json with discovery entry points (AC: #1, #2)
  - [x] Add global shortcut "Discover" with callback_id `discover_shortcut`
  - [x] Add slash command `/discover` with description
  - [x] Ensure `im:history` scope is added for DM @mention support (if needed)
  - [x] Keep existing sample entries for backward compatibility or remove if agreed

- [x] Task 2: Create discovery flow stub in flows/ (AC: #6)
  - [x] Create `flows/discovery.py` with `run_discovery(query, user_id, channel_id, thread_ts, say, client)` stub
  - [x] Stub should log the query and post a placeholder "Discovery results will appear here" message in the thread
  - [x] Use structured logging (audit_log with action="search")

- [x] Task 3: Add discovery shortcut listener (AC: #1, #4, #5)
  - [x] Create `listeners/shortcuts/discovery.py` with handler for `discover_shortcut`
  - [x] Handler calls `ack()` immediately, opens modal with text input and optional channel selector
  - [x] Register in `listeners/shortcuts/__init__.py`

- [x] Task 4: Add discovery shortcut modal view submission handler (AC: #1, #4, #5, #6)
  - [x] Create `listeners/views/discovery_view.py` with handler for modal submission callback_id `discover_view`
  - [x] Handler calls `ack()`, extracts query text, posts "Searching..." in selected channel/DM thread
  - [x] Defers to `flows/discovery.run_discovery()` via lazy listener or background thread
  - [x] Register in `listeners/views/__init__.py`

- [x] Task 5: Add /discover slash command listener (AC: #2, #4, #5, #6)
  - [x] Create `listeners/commands/discovery.py` with handler for `/discover`
  - [x] Handler calls `ack()` immediately
  - [x] Posts ephemeral "Searching..." to user
  - [x] Defers to `flows/discovery.run_discovery()` via lazy listener or background thread
  - [x] Register in `listeners/commands/__init__.py`

- [x] Task 6: Update @mention handler for discovery (AC: #3, #4, #5, #6)
  - [x] Modify `listeners/events/app_mention.py` to extract query text from mention
  - [x] Strip bot mention from text to get clean query
  - [x] Post "Searching..." in the message thread (using thread_ts)
  - [x] Defer to `flows/discovery.run_discovery()` via background thread
  - [x] Use structured logging

- [x] Task 7: Add tests and run ruff (AC: all)
  - [x] Add tests for each entry point: shortcut opens modal, command acks and posts, mention routes to discovery
  - [x] Test that all handlers call ack() first (where applicable)
  - [x] Test that flows/discovery.run_discovery stub is called with correct params
  - [x] Run pytest; all existing + new tests pass
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 2 objective:** Users can ask questions in natural language and receive structured answers with links (existing/partial/none). This is the first epic to build user-facing functionality beyond the foundation.

**Story placement:** First story in Epic 2. This story creates the **entry points only**—the three ways users initiate a discovery query (shortcut, slash command, @mention). It does NOT implement actual search (Story 2.2 = Jira search, 2.3 = Confluence search) or result formatting (Story 2.4 = Block Kit response). The flow stub in `flows/discovery.py` will be wired to real search in subsequent stories.

**FRs covered:** FR1 (natural-language discovery entry), NFR5 (ack within 3s), NFR4 (conversational UX).

**Critical constraint — Entry points only:** Do NOT implement Jira search, Confluence search, semantic ranking, or Block Kit result cards. The `flows/discovery.py` stub accepts the query and posts a placeholder response. Stories 2.2–2.4 will implement the actual search and response logic.

**Critical constraint — Lazy listeners / async:** All entry points must ack within 3 seconds. Since discovery queries will involve Jira + Confluence API calls + LLM reasoning (implemented in later stories), the handler MUST defer long work. For Socket Mode, use either:
- **Lazy listeners** (`ack` + `lazy` function pattern): `app.command("/discover")(ack=ack_fn, lazy=[process_fn])`
- **Background thread**: `ack()` then spawn a thread to call `flows/discovery.run_discovery()`

The Bolt for Python lazy listener pattern splits the handler into an `ack` function (called immediately) and one or more `lazy` functions (run afterward in a separate thread). In Socket Mode, the `ThreadLazyListenerRunner` handles this automatically.

**Global shortcuts have NO channel context:** A global shortcut `trigger_id` allows opening a modal but does NOT provide a channel_id. The modal should include a channel/conversation selector OR default to posting results back in the user's DM. The UX spec allows DM or channel.

**@mention text parsing:** The `app_mention` event body includes `event.text` which contains the bot mention (e.g., `<@U12345> what tools exist for feature flags?`). Strip the `<@BOTID>` prefix to get the clean query text.

### Project Structure Notes

**Target changes (from architecture.md):**

```
sidekick-slack-bot/
├── manifest.json                    # MODIFY: add discover shortcut + /discover command
├── listeners/
│   ├── commands/
│   │   ├── __init__.py              # MODIFY: register discovery command
│   │   └── discovery.py             # NEW: /discover handler
│   ├── events/
│   │   └── app_mention.py           # MODIFY: route @mentions to discovery
│   ├── shortcuts/
│   │   ├── __init__.py              # MODIFY: register discovery shortcut
│   │   └── discovery.py             # NEW: discover shortcut handler
│   └── views/
│       ├── __init__.py              # MODIFY: register discovery view
│       └── discovery_view.py        # NEW: modal submission handler
├── flows/
│   └── discovery.py                 # NEW: discovery flow stub
└── tests/
    ├── listeners/
    │   ├── commands/
    │   │   └── test_discovery_command.py    # NEW
    │   ├── shortcuts/
    │   │   └── test_discovery_shortcut.py   # NEW
    │   └── events/
    │       └── test_app_mention.py          # MODIFY: add discovery routing tests
    └── flows/
        └── test_discovery_flow.py           # NEW
```

**Alignment with architecture.md:** Architecture specifies `listeners/commands/discovery.py`, `listeners/shortcuts/discovery.py`, `listeners/events/app_mention.py`, and `flows/discovery.py`. This story creates the first three and the flow stub. Do NOT create `tools/jira/search_initiatives.py`, `tools/confluence/search_kb.py`, or `tools/agentcore/`—those are Stories 2.2, 2.3, and beyond.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Shortcut callback_id** | `discover_shortcut` (global shortcut) |
| **Slash command** | `/discover` — text after command is the query |
| **@mention** | `app_mention` event — strip `<@BOT_ID>` from text |
| **Ack** | All handlers call `ack()` within 3 seconds (NFR5) |
| **Progress indicator** | "Searching..." posted ephemeral (command) or in thread (mention) or via modal ack (shortcut) |
| **Thread context** | Use `thread_ts` for replies; set `thread_ts = event.get("thread_ts", event["ts"])` for mentions |
| **Lazy/async** | Use lazy listener pattern or background thread for deferred work |
| **Flow stub** | `flows/discovery.run_discovery(query, user_id, channel_id, thread_ts, say, client)` |
| **Logging** | Use `get_logger(__name__)` from config.logging; `audit_log(action="search")` for discovery queries |
| **Naming** | snake_case functions, CapWords classes (PEP 8) |

### Architecture Compliance

- **Listener structure:** `listeners/{category}/` with `register(app)` per category. [Source: architecture.md#Structure Patterns]
- **Ack within 3s:** Call `ack()` first in all handlers that require it (shortcuts, commands). [Source: architecture.md#Communication Patterns]
- **Lazy listeners:** For long work, use lazy listeners or ack + async. [Source: architecture.md#Communication Patterns]
- **flows/ orchestration:** `flows/discovery.py` orchestrates across tools. [Source: architecture.md#Component Boundaries]
- **Structured logging:** Use structlog with audit_log for search actions. [Source: architecture.md#Format Patterns]
- **PEP 8:** snake_case, CapWords. [Source: architecture.md#Naming Patterns]
- **Ruff:** line-length=125, quote-style="double". [Source: pyproject.toml]
- **Error handling:** Try/except at listener boundaries; log full traceback; respond with fallback. [Source: architecture.md#Process Patterns]

### Library/Framework Requirements

- **slack-bolt==1.27.0** — Already in requirements.txt. Provides `App.shortcut()`, `App.command()`, `App.event()`, lazy listener support.
- **structlog==25.5.0** — Already in requirements.txt. Used via `config.logging.get_logger()` and `audit_log()`.
- **No new dependencies.** All entry point handling is via Bolt's built-in listener registration. No new packages needed.

### File Structure Requirements

- **Create:** `listeners/shortcuts/discovery.py`, `listeners/commands/discovery.py`, `listeners/views/discovery_view.py`, `flows/discovery.py`
- **Modify:** `manifest.json`, `listeners/shortcuts/__init__.py`, `listeners/commands/__init__.py`, `listeners/views/__init__.py`, `listeners/events/app_mention.py`
- **Do NOT create:** `tools/jira/search_initiatives.py`, `tools/confluence/search_kb.py`, `tools/agentcore/`, Block Kit response templates (Story 2.4)
- **Do NOT modify:** `config/`, `tools/`, `app.py` (no changes needed)

### Testing Requirements

- Run `pytest .` before marking done. All existing 36 tests must pass + new tests.
- **Test discovery shortcut:** Mock `ack()` and `client.views_open()`; verify modal is opened with text input block.
- **Test discovery modal submission:** Mock `ack()` and `say()`; verify "Searching..." posted and `run_discovery` called.
- **Test /discover command:** Mock `ack()` and `respond()`; verify ephemeral "Searching..." and `run_discovery` called with command text.
- **Test @mention:** Mock `say()`; verify thread reply with "Searching..." and `run_discovery` called with stripped query.
- **Test ack compliance:** All new handlers that require ack call it first.
- **Test flow stub:** `run_discovery()` logs the query and posts placeholder.
- Run ruff check and format.

### Previous Story Intelligence

**From Story 1.4 (Structured Logging):**
- `config/logging.py` provides `get_logger(name)` and `audit_log(logger, action, ...)`. Use `action="search"` for discovery queries.
- All listeners use `logger.exception()` for error handling (not `logger.error(e)`).
- `app.py` uses `create_app()` factory pattern. Listeners registered via `register_listeners(app)`.
- structlog pinned to `==25.5.0`.
- 36 tests pass; test isolation via `tests/conftest.py` autouse fixture.

**From Story 1.3 (Client Stubs):**
- `tools/jira/client.py` has `JiraClient.search_initiatives(query)` stub returning `[]`.
- `tools/confluence/client.py` has `ConfluenceClient.search_kb(query)` stub returning `[]`.
- `tools/__init__.py` re-exports both clients.
- Do NOT wire these clients in this story—Story 2.2 and 2.3 will connect them to the flow.

**Key patterns established:**
- Listener files export a callback function; `__init__.py` has `register(app)` that wires it.
- Error handling: try/except at boundary; `logger.exception()`; fallback user message.
- Import order: stdlib → third-party → local.
- Ruff: line-length=125, quote-style="double".

### Latest Tech Information

**Slack Bolt for Python — Lazy Listeners (v1.27.0):**
- Split handler into `ack` function and `lazy` function list.
- Pattern: `app.command("/discover")(ack=ack_fn, lazy=[process_fn])`
- In Socket Mode, `ThreadLazyListenerRunner` runs lazy functions in background threads.
- Lazy functions receive same kwargs as regular handlers EXCEPT `ack` (already called).
- Alternative: call `ack()` in handler, then spawn `threading.Thread(target=process_fn, args=(...))`.

**Slack Block Kit — Modal with Text Input:**
```python
client.views_open(
    trigger_id=shortcut["trigger_id"],
    view={
        "type": "modal",
        "callback_id": "discover_view",
        "title": {"type": "plain_text", "text": "Discover"},
        "submit": {"type": "plain_text", "text": "Search"},
        "blocks": [
            {
                "type": "input",
                "block_id": "query_block",
                "element": {
                    "type": "plain_text_input",
                    "action_id": "query_input",
                    "placeholder": {"type": "plain_text", "text": "e.g., Is there a tool for feature flags?"}
                },
                "label": {"type": "plain_text", "text": "What are you looking for?"}
            },
            {
                "type": "input",
                "block_id": "channel_block",
                "element": {
                    "type": "conversations_select",
                    "action_id": "channel_select",
                    "default_to_current_conversation": true
                },
                "label": {"type": "plain_text", "text": "Post results to"},
                "optional": true
            }
        ]
    }
)
```

**Slack @mention text format:** `<@U12345> query text here` — strip with regex: `re.sub(r"<@[A-Z0-9]+>\s*", "", text).strip()`

### Project Context Reference

- No project-context.md found in repo. Rely on architecture.md, epics.md, PRD, UX spec.

### References

- [Source: epics.md#Story 2.1 — Discovery Flow Entry Points]
- [Source: architecture.md#Communication Patterns — ack within 3s, lazy listeners]
- [Source: architecture.md#Structure Patterns — listeners/{category}/register(app)]
- [Source: architecture.md#Component Boundaries — flows/ orchestration]
- [Source: architecture.md#Complete Project Directory Structure — listeners/commands/discovery.py, listeners/shortcuts/discovery.py, flows/discovery.py]
- [Source: ux-design-specification.md#Discovery & Query Flow — entry points, "Searching..." indicator, thread_ts]
- [Source: PRD#7.1 — Discovery & Query Flow requirements]
- [Source: 1-4-add-structured-logging-and-audit-schema.md — logging patterns, get_logger, audit_log]
- [Source: 1-3-add-jira-and-confluence-client-stubs.md — tools/ structure, client stubs]

---

**Ultimate context engine analysis completed** — comprehensive developer guide created. Status set to ready-for-dev.

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus (Cursor)

### Debug Log References

No blocking issues encountered. All 61 tests pass (36 existing + 25 new). Ruff check and format pass cleanly.

### Completion Notes List

- **Task 1:** Updated `manifest.json` — added "Discover" global shortcut (`discover_shortcut`), `/discover` slash command, and `im:history` bot scope. Kept existing sample entries for backward compatibility.
- **Task 2:** Created `flows/discovery.py` with `run_discovery()` stub that logs audit events (action="search") and posts "Discovery results will appear here". Added `run_discovery_async()` helper for background thread execution.
- **Task 3:** Created `listeners/shortcuts/discovery.py` — handles `discover_shortcut`, calls `ack()` immediately, opens modal with query text input and optional conversation selector.
- **Task 4:** Created `listeners/views/discovery_view.py` — handles `discover_view` modal submission, calls `ack()`, posts "Searching..." in selected channel (falls back to DM if no channel selected), defers to `run_discovery_async()`.
- **Task 5:** Created `listeners/commands/discovery.py` — handles `/discover`, calls `ack()` immediately, responds with "Searching..." ephemeral, defers to `run_discovery_async()`. Includes empty-query validation.
- **Task 6:** Rewrote `listeners/events/app_mention.py` — strips `<@BOT_ID>` from text via regex, uses `thread_ts` for threaded replies, posts "Searching..." and defers to `run_discovery_async()`. Uses structured logging with `audit_log(action="search")`.
- **Task 7:** Created 25 new tests across 5 test files. Updated `test_ack_compliance.py` with 3 new ack compliance tests for discovery handlers. All 61 tests pass. Ruff check and format pass.

### File List

**New files:**
- `sidekick-slack-bot/flows/discovery.py`
- `sidekick-slack-bot/listeners/shortcuts/discovery.py`
- `sidekick-slack-bot/listeners/views/discovery_view.py`
- `sidekick-slack-bot/listeners/commands/discovery.py`
- `sidekick-slack-bot/tests/flows/__init__.py`
- `sidekick-slack-bot/tests/flows/test_discovery_flow.py`
- `sidekick-slack-bot/tests/listeners/shortcuts/test_discovery_shortcut.py`
- `sidekick-slack-bot/tests/listeners/views/test_discovery_view.py`
- `sidekick-slack-bot/tests/listeners/commands/test_discovery_command.py`

**Modified files:**
- `sidekick-slack-bot/manifest.json`
- `sidekick-slack-bot/listeners/shortcuts/__init__.py`
- `sidekick-slack-bot/listeners/views/__init__.py`
- `sidekick-slack-bot/listeners/commands/__init__.py`
- `sidekick-slack-bot/listeners/events/app_mention.py`
- `sidekick-slack-bot/tests/listeners/events/test_app_mention.py`
- `sidekick-slack-bot/tests/listeners/test_ack_compliance.py`

## Senior Developer Review (AI)

**Reviewer:** ai-experience | **Date:** 2026-02-18 | **Model:** Claude claude-4.6-opus (Cursor)

**Issues Found:** 2 High, 4 Medium, 4 Low — **All HIGH and MEDIUM fixed.**

| # | Severity | Fix | Description |
|---|----------|-----|-------------|
| H1 | HIGH | FIXED | @mention regex stripped ALL user mentions, not just bot — added `count=1` |
| H2 | HIGH | FIXED | `/discover` command passed `thread_ts=None` — now posts non-ephemeral "Searching..." and captures ts for threading |
| M1 | MEDIUM | FIXED | Added `audit_log` calls to shortcut, command, and view handlers |
| M2 | MEDIUM | FIXED | Removed dead `logger=None` parameter from `app_mention_callback` |
| M3 | MEDIUM | FIXED | Mocked `run_discovery_async` in tests that were leaking background threads |
| M4 | MEDIUM | FIXED | Added fallback DM error notification in view handler |
| L1 | LOW | OPEN | Inconsistent type hints on `say` param in `run_discovery` |
| L2 | LOW | OPEN | Exception tests only verify "no crash", don't assert logging |
| L3 | LOW | FIXED | Command handler nested except now logs instead of `pass` |
| L4 | LOW | FIXED | Added type hints to `app_mention_callback` params |

**Outcome:** All HIGH/MEDIUM fixed. 4 LOW items remain open (non-blocking). All 61 tests pass, ruff clean.

## Change Log

- 2026-02-18: Implemented Story 2.1 — Discovery Flow Entry Points. Added three discovery entry points (global shortcut, /discover slash command, @mention routing), discovery flow stub, and comprehensive test suite (25 new tests). All 61 tests pass, ruff clean.
- 2026-02-18: Code review fixes — Fixed @mention regex to strip only first mention (H1), added thread_ts support to /discover command (H2), added audit_log to all handlers (M1), removed dead parameter (M2), fixed test thread leaks (M3), added fallback error notification in view handler (M4), added type hints and improved error logging. All 61 tests pass, ruff clean.
