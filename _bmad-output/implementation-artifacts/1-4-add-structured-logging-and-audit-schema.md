# Story 1.4: Add Structured Logging and Audit Schema

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want CloudWatch-compatible structured logging with audit keys,
so that actions can be audited and traced (NFR3, FR14).

## Acceptance Criteria

1. **Given** the bot is running (Story 1.1–1.3)
**When** any listener or tool performs an action
**Then** logs use structured JSON with keys: `level`, `location`, `message`, `timestamp`, `service`
2. **And** audit actions include: `action` (ticket_create|slack_send|search|nl_extraction|error), `actor_id`, `resource_id`, `status`
3. **And** listeners call `ack()` within 3 seconds (NFR5)
4. **And** AWS Powertools Logger or structlog is used per architecture

## Tasks / Subtasks

- [x] Task 1: Add structured logging dependency and config module (AC: #1, #4)
  - [x] Add aws-lambda-powertools or structlog to requirements.txt
  - [x] Create config or shared logging module with JSON output for CloudWatch
  - [x] Define standard keys: level, location, message, timestamp, service
- [x] Task 2: Implement audit schema and helper (AC: #2)
  - [x] Create audit logging helper that adds: action, actor_id, resource_id, status
  - [x] Support action types: ticket_create, slack_send, search, nl_extraction, error
- [x] Task 3: Replace basicConfig in app.py with structured logger (AC: #1)
  - [x] Initialize structured logger in app.py
  - [x] Ensure all existing log calls use the new logger
- [x] Task 4: Verify ack() within 3 seconds in listeners (AC: #3)
  - [x] Audit all listener handlers; confirm ack() is called first (lazy listeners if needed)
  - [x] Add tests or manual verification
- [x] Task 5: Add tests and run ruff (AC: all)
  - [x] Add tests for logger output format and audit keys
  - [x] Run pytest and ruff check/format

## Dev Notes

### Developer Context

**Epic 1 objective:** Establish bot foundation—Bolt runs, receives Slack events, has skeleton tools and logging. Enables all subsequent epics (Discovery, New Initiative, Status notifications).

**Story placement:** Fourth story. Story 1.1 created Bolt scaffold; 1.2 added config/, tools/, flows/; 1.3 added Jira/Confluence client stubs. This story adds **structured logging and audit schema**—no new external integrations, but foundational for NFR3 (auditability) and FR14 (actions logged). Epic 2+ stories will instrument listeners and tools with audit logs.

**Critical constraint:** Use AWS Powertools Logger **or** structlog per architecture. Both produce CloudWatch-compatible JSON. Powertools is Lambda-optimized but works standalone; structlog is framework-agnostic and often simpler for long-running Socket Mode apps. Architecture explicitly allows either—choose based on minimal complexity for Bolt/Socket Mode.

**Audit scope (from architecture):** ticket_create, slack_send, search, nl_extraction, errors. In Story 1.4, we primarily **define the schema and wire the logger**; actual audit events will be added in later stories when those actions exist. Ensure the logging infra is ready: standard keys + audit extension keys.

**Previous story (1.3) outcome:** tools/jira, tools/confluence exist with client stubs. app.py uses `logging.basicConfig(level=logging.DEBUG)`—replace with structured logger. Listeners (events, messages, commands, shortcuts, views, actions) exist from starter; no lazy listeners yet.

### Project Structure Notes

**Target changes (from architecture.md):**

```
sidekick-slack-bot/
├── config/
│   ├── __init__.py
│   ├── settings.py
│   └── logging.py         # NEW: structured logger setup, audit helper
├── app.py                 # MODIFY: use structured logger instead of basicConfig
└── (listeners, tools unchanged structurally; will use logger in future stories)
```

**Alignment:** Architecture specifies "Structured logging in all listeners/tools" (Cross-Cutting). Story 1.4 establishes the infra; instrumentation in listeners/tools happens when those flows are implemented. Do NOT add flows/discovery.py or tools/agentcore/—those are Epic 2+.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Structured JSON** | Every log line: JSON with `level`, `location`, `message`, `timestamp`, `service` |
| **Audit extension** | For audit events: add `action`, `actor_id`, `resource_id`, `status` |
| **action values** | ticket_create, slack_send, search, nl_extraction, error |
| **Logger choice** | AWS Powertools Logger or structlog (architecture allows either) |
| **CloudWatch** | Format compatible with CloudWatch Logs Insights |
| **ack() rule** | All listeners must call `ack()` within 3 seconds (use lazy listeners for long work) |

**Ruff:** line-length=125, quote-style="double". [Source: architecture.md, pyproject.toml]

### Architecture Compliance

- **CloudWatch structured logging:** Architecture specifies CloudWatch; JSON per log line. [Source: architecture.md#Data Architecture, Format Patterns]
- **Standard keys:** level, location, message, timestamp, service. [Source: architecture.md#Format Patterns]
- **Audit extension:** action, actor_id, resource_id, status for audit events. [Source: architecture.md#Format Patterns]
- **Audit scope:** ticket create, Slack send, search, NL extraction, errors. [Source: architecture.md#Party Mode Enhancements]
- **ack within 3s:** Bolt listener rule—call ack() first. [Source: architecture.md#Communication Patterns]
- **Enforcement:** "Emit structured JSON logs with audit keys for actions." [Source: architecture.md#Enforcement Guidelines]

### Library/Framework Requirements

- **Option A – AWS Powertools Logger:** `aws-lambda-powertools` (Logger works outside Lambda; omit @inject_lambda_context). Latest stable ~2.x or 3.x. Produces JSON; includes level, location, message, timestamp, service.
- **Option B – structlog:** `structlog` with `structlog.processors.JSONRenderer`. Framework-agnostic; well-suited for long-running Socket Mode. Add standard processors for timestamp, level, etc.
- **Do NOT add both**—choose one. Recommend structlog for Socket Mode (simpler, no Lambda assumptions).

### File Structure Requirements

- **Create:** config/logging.py (or equivalent) with logger setup and audit helper
- **Modify:** app.py—replace logging.basicConfig with structured logger init
- **Do NOT create:** flows/, tools/agentcore/, or new listener files for audit—this story is infra only
- **Do NOT modify:** tools/jira, tools/confluence—they will use the logger in Epic 2 when implementing search

### Previous Story Intelligence (1.3)

**Key learnings:**
- Project lives at sidekick-slack-bot/; run commands from project root
- config/settings.py uses python-dotenv; SLACK_BOT_TOKEN, SLACK_APP_TOKEN
- Ruff: line-length=125, quote-style="double"
- tools/__init__.py re-exports JiraClient, ConfluenceClient
- tests/tools/ has test_jira_client.py, test_confluence_client.py
- app.py imports config.settings; code review fixed import order (stdlib → third-party → local)

**Apply to 1.4:** Add config/logging.py following same config/ patterns. Logger should be importable from config or a dedicated module. Ensure no circular imports (logging may be used by config—keep logging module independent). Listeners get logger via import; no need to pass through app.

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- Add tests for logging output: verify JSON structure, standard keys present, audit keys when audit helper is used.
- Run ruff check and format.

### Latest Tech Information (Web Research)

**AWS Powertools Logger (Python):**
- Latest: v2.16.2+ (docs), v3.23/3.24 in changelog
- Standard fields: level, location, message, timestamp, service, xray_trace_id (when X-Ray enabled)
- Use `LOG_LEVEL` env or level param; `POWERTOOLS_SERVICE_NAME` for service
- Works standalone; @inject_lambda_context optional for Lambda only
- Ref: https://docs.aws.amazon.com/powertools/python/latest/core/logger/

**structlog:**
- Framework-agnostic; JSON via structlog.processors.JSONRenderer
- Add TimestampStamper, add_log_level for standard keys
- Bind custom keys (action, actor_id, etc.) for audit events

### Project Context Reference

- ○ No project-context.md found in repo. Rely on architecture.md, epics.md, PRD, UX spec.

### References

- [Source: epics.md#Story 1.4]
- [Source: architecture.md#Format Patterns, Data Architecture, Enforcement Guidelines]
- [Source: architecture.md#Communication Patterns (ack within 3s)]
- [Source: 1-3-add-jira-and-confluence-client-stubs.md#Dev Notes, Completion Notes]
- [Source: PRD#9 Security & Permissions - actions logged for auditability]

---

**Ultimate context engine analysis completed** — comprehensive developer guide created. Status set to ready-for-dev.

## Dev Agent Record

### Agent Model Used

Composer (bmad-bmm-dev-story)

### Debug Log References

### Completion Notes List

- Implemented structured logging with structlog (CloudWatch-compatible JSON per line). Standard keys: level, location, message, timestamp, service.
- Added config/logging.py with configure_logging(), get_logger(), and audit_log() helper. Audit keys: action, actor_id, resource_id, status. Action types: ticket_create, slack_send, search, nl_extraction, error.
- Replaced logging.basicConfig in app.py with configure_logging(). Integrated structlog with stdlib via ProcessorFormatter so both structlog and Bolt’s logger emit JSON.
- Audited all ack-requiring listeners (shortcuts, commands, actions, views); each calls ack() first. Added tests/config/test_logging.py and tests/listeners/test_ack_compliance.py.
- All 33 tests pass; ruff check and format pass.

### Senior Developer Review (AI) — 2026-02-18

**Review outcome:** 4 HIGH, 4 MEDIUM, 2 LOW issues found. All HIGH and MEDIUM fixed automatically.

**Fixes applied:**
- H1: Strengthened test assertions — strict validation of required `location` and `message` keys (no OR fallbacks)
- H2: `audit_log()` now emits at ERROR level for `action="error"` instead of always INFO
- H3: `_ensure_message` processor removes duplicate `event` key after copying to `message` (clean JSON output)
- H4: All listener error handlers updated from `logger.error(e)` to `logger.exception()` for full traceback; command handler adds user fallback message
- M5: Runtime `ValueError` for invalid audit action types (not just type-hint enforcement)
- M6: `app.py` refactored to `create_app()` factory; `configure_logging()` no longer runs at import time
- M7: `structlog` pinned to exact version `==25.5.0` (was `>=24.1.0`)
- M8: Added `tests/conftest.py` with `autouse` fixture to reset global logging state between tests

**Remaining (LOW, not fixed):**
- L9: `get_logger()` return type is `BoundLoggerLazyProxy`, not `BoundLogger` (cosmetic type hint)
- L10: No tests for non-DEBUG log level configuration

**Post-fix validation:** 36 tests pass; ruff clean.

### File List

- sidekick-slack-bot/requirements.txt (modified — pinned structlog==25.5.0)
- sidekick-slack-bot/config/logging.py (new — structured logger, audit helper with runtime validation)
- sidekick-slack-bot/app.py (modified — create_app() factory, configure_logging inside guard)
- sidekick-slack-bot/tests/config/test_logging.py (new — 7 tests for JSON format, audit keys, error level, validation)
- sidekick-slack-bot/tests/listeners/test_ack_compliance.py (new — 4 ack compliance tests)
- sidekick-slack-bot/tests/conftest.py (new — logging state isolation fixture)
- sidekick-slack-bot/listeners/shortcuts/sample_shortcut.py (modified — logger.exception)
- sidekick-slack-bot/listeners/commands/sample_command.py (modified — logger.exception + user fallback)
- sidekick-slack-bot/listeners/actions/sample_action.py (modified — logger.exception)
- sidekick-slack-bot/listeners/views/sample_view.py (modified — logger.exception)
- sidekick-slack-bot/listeners/events/app_home_opened.py (modified — logger.exception)
- sidekick-slack-bot/listeners/messages/sample_message.py (modified — logger.exception)

## Change Log

- 2026-02-18: Story 1.4 implementation complete. Added structlog, config/logging.py with structured JSON and audit helper, updated app.py, added logging and ack compliance tests.
- 2026-02-18: Code review — fixed 8 issues (4 HIGH, 4 MEDIUM). Strengthened tests, added runtime audit validation, fixed error logging in listeners, refactored app.py, added test isolation. 36 tests pass.
