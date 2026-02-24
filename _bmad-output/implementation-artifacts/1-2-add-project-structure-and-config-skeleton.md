# Story 1.2: Add Project Structure and Config Skeleton

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want the project structure (listeners/, tools/, config/, flows/) and config skeleton,
So that I can organize code per the architecture.

## Acceptance Criteria

**Given** the Bolt starter is running (Story 1.1)
**When** I add `config/`, `tools/`, `flows/` directories and `config/settings.py`, `config/green_stack.py` stubs
**Then** the structure matches the architecture document
**And** config loads env vars (e.g., SLACK_BOT_TOKEN, SLACK_APP_TOKEN) with sane defaults for local dev
**And** listeners remain functional

## Tasks / Subtasks

- [x] Task 1: Add project structure directories (AC: #1)
  - [x] Add `config/` with `__init__.py`
  - [x] Add `tools/` with `__init__.py`
  - [x] Add `flows/` with `__init__.py`
  - [x] Verify structure matches architecture.md#Complete Project Directory Structure
- [x] Task 2: Add config skeleton (AC: #2)
  - [x] Add `config/settings.py` that loads SLACK_BOT_TOKEN, SLACK_APP_TOKEN from env
  - [x] Add sane defaults for local dev (e.g., empty string or placeholder)
  - [x] Add `config/green_stack.py` stub (placeholder for KB links, snippets)
  - [x] Add or verify `.env.example` with required env var names
- [x] Task 3: Verify listeners remain functional (AC: #3)
  - [x] Ensure app.py and register_listeners still work
  - [x] Run pytest and confirm all tests pass
  - [x] Run ruff check/format

## Dev Notes

### Developer Context

**Epic 1 objective:** Establish bot foundation—Bolt runs, receives Slack events, has skeleton tools and logging. Enables all subsequent epics (Discovery, New Initiative, Status notifications).

**Story placement:** Second story. Story 1.1 created Bolt scaffold via `slack create`; project lives at `sidekick-slack-bot/`. This story adds the architecture-mandated structure (config/, tools/, flows/) and config skeleton. No Jira/Confluence clients yet—Story 1.3. No structured logging—Story 1.4.

**Critical constraint:** Structure MUST match architecture.md exactly. config/ holds env and green stack; tools/ will hold Jira/Confluence in 1.3; flows/ will hold orchestration. Do NOT add client implementations—stubs/directories only. Listeners (from 1.1) must remain functional.

**Previous story (1.1) outcome:** Bolt starter at `sidekick-slack-bot/` with app.py, listeners/, manifest.json, pyproject.toml, requirements.txt, tests/. python-dotenv already in requirements.txt. Ruff line-length=125, quote-style="double". Code review (2026-02-18) fixed E402 import order, app_mention error handling, .slack/ in .gitignore.

### Project Structure Notes

**Target structure (from architecture.md) - create only what this story requires:**

```
sidekick-slack-bot/          # Existing from 1.1
├── config/                  # NEW this story
│   ├── __init__.py
│   ├── green_stack.py       # Stub - Green stack standards (KB links, snippets)
│   └── settings.py          # Env, SSM, Secrets Manager - start with env vars only
├── flows/                   # NEW this story - empty __init__ only
│   └── __init__.py
├── listeners/               # EXISTING - do not modify
├── tools/                   # NEW this story - __init__.py only (clients in 1.3)
│   └── __init__.py
└── ... (app.py, tests/, etc. unchanged)
```

**Alignment:** Architecture specifies config/ for green stack + settings; tools/ for Jira/Confluence (add clients in 1.3); flows/ for orchestration. Do NOT add tools/jira/, tools/confluence/, or flows/*.py modules—this story is skeleton only.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Config loading** | python-dotenv (already in requirements.txt) for .env |
| **Env vars** | SLACK_BOT_TOKEN, SLACK_APP_TOKEN; sane defaults for local dev (e.g., "" or os.getenv with default) |
| **settings.py** | Load env vars; optional: placeholder for SSM/Secrets Manager (defer to later) |
| **green_stack.py** | Stub module—placeholder dict or empty; real content in later stories |
| **.env.example** | List SLACK_BOT_TOKEN=, SLACK_APP_TOKEN= (no real values) |

**Ruff:** Unchanged from 1.1—line-length=125, exclude=[".venv","venv"], quote-style="double". [Source: architecture.md#Format Patterns, pyproject.toml]

### Architecture Compliance

- **config/ boundaries:** Green stack, env, secrets; no business logic. [Source: architecture.md#Component Boundaries]
- **tools/ structure:** Create top-level __init__.py only; jira/, confluence/ subdirs added in Story 1.3. [Source: architecture.md#Project Structure & Boundaries]
- **flows/ structure:** Create __init__.py only; orchestration modules in later stories. [Source: architecture.md]
- **PEP 8:** snake_case for functions/variables, CapWords for classes. [Source: architecture.md#Naming Patterns]
- **Listeners:** Must continue to work; register_listeners(app) unchanged. [Source: architecture.md#Structure Patterns]

### Library/Framework Requirements

- **python-dotenv:** Already in requirements.txt (1.0.1). Use for loading .env. Do not add new deps.
- **slack-bolt 1.27.0:** Unchanged. Config is consumed by app; do not change Bolt wiring.
- **Ruff, pytest:** Unchanged from 1.1.

### File Structure Requirements

- **Do NOT add:** tools/jira/, tools/confluence/, tools/agentcore/, flows/*.py (discovery.py, new_initiative.py, etc.)—those are Story 1.3+.
- **Do add:** config/__init__.py, config/settings.py, config/green_stack.py; tools/__init__.py; flows/__init__.py; .env.example.
- **Do NOT modify:** listeners/, app.py structure, existing tests—only add new dirs and config. Verify imports resolve (app.py may need no changes if config is not yet imported).

### Previous Story Intelligence (1.1)

**Key learnings:**
- Project output is `sidekick-slack-bot/`; run commands from sidekick/ parent or inside sidekick-slack-bot/
- Bolt starter layout: app.py, listeners/ with actions, commands, events, messages, shortcuts, views subdirs
- Story 1.1 explicitly did NOT add config/, tools/, flows/—that is this story
- Code review 2026-02-18: E402 import order (stdlib→third-party→local), app_mention try/except with reduced logging, .slack/ in .gitignore, test_say_exception for error path
- Create logs/ if pytest expects it (pyproject references logs/pytest.log)—already done in 1.1
- Files created in 1.1: app.py, listeners/*, manifest.json, pyproject.toml, requirements.txt, tests/*

**Apply to 1.2:** When adding config/, ensure no circular imports. settings.py should be importable without pulling in listeners. Use lazy load or simple module-level getenv if app.py needs config later.

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- No new test files required for config skeleton ( Story 1.2 AC does not require config unit tests).
- If app.py imports config, verify app still starts and listeners respond.

### References

- [Source: epics.md#Story 1.2]
- [Source: architecture.md#Project Structure & Boundaries, Implementation Patterns, Component Boundaries]
- [Source: architecture.md#Complete Project Directory Structure]
- [Source: 1-1-initialize-bolt-python-project.md#Dev Notes, Completion Notes]
- python-dotenv: https://pypi.org/project/python-dotenv/

---

**Ultimate context engine analysis completed** — comprehensive developer guide created. Status set to ready-for-dev.

## Dev Agent Record

### Agent Model Used

Composer (dev-story workflow)

### Debug Log References

### Completion Notes List

- Added config/, tools/, flows/ with __init__.py per architecture.md
- Added config/settings.py loading SLACK_BOT_TOKEN, SLACK_APP_TOKEN from env via python-dotenv with empty-string defaults
- Added config/green_stack.py stub (GREEN_STACK = {})
- .env.example already present from Story 1.1; verified it lists required env vars
- All 15 pytest tests pass; ruff check and format pass; listeners remain functional
- **Code review (2026-02-18):** Wired app.py to use config.settings (fix architecture boundary); removed redundant load_dotenv(); added tests/config/test_settings.py for config regression coverage; all 17 tests pass

### File List

sidekick-slack-bot/app.py
sidekick-slack-bot/config/__init__.py
sidekick-slack-bot/config/settings.py
sidekick-slack-bot/config/green_stack.py
sidekick-slack-bot/tools/__init__.py
sidekick-slack-bot/flows/__init__.py
sidekick-slack-bot/tests/config/__init__.py
sidekick-slack-bot/tests/config/test_settings.py

## Change Log

- Added project structure (config/, tools/, flows/) and config skeleton; listeners remain functional (2026-02-18)
- Code review fixes: app.py uses config.settings; added config unit tests; updated File List (2026-02-18)
