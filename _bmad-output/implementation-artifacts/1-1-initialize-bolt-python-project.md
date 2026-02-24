# Story 1.1: Initialize Bolt Python Project

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want a working Bolt for Python Slack bot scaffold,
So that I have the foundation for building Sidekick.

## Acceptance Criteria

**Given** a clean project directory
**When** I run `slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template`
**Then** the project initializes with `app.py`, `listeners/`, `manifest.json`, `pyproject.toml`, and runs via Socket Mode
**And** the app responds to a basic slash command or app_mention
**And** Ruff and pytest are configured per the starter

## Tasks / Subtasks

- [x] Task 1: Run Slack CLI create command (AC: #1–4)
  - [x] Ensure Slack CLI is installed (`slack --version`)
  - [x] Run `slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template` from intended project root
  - [x] Verify output directory contains: `app.py`, `listeners/`, `manifest.json`, `pyproject.toml`, `requirements.txt`
  - [x] Create `logs/` directory if pytest log path expects it (pyproject references `logs/pytest.log`)
- [x] Task 2: Configure and run the app (AC: #4)
  - [x] Set env vars: `SLACK_BOT_TOKEN` (Bot User OAuth Token), `SLACK_APP_TOKEN` (App-Level Token with `connections:write`)
  - [x] Run `pip install -r requirements.txt` (manual install required; Bolt Python has no auto-install via Slack CLI)
  - [x] Run `python app.py` and confirm Socket Mode connection
  - [x] Verify app responds to `/sample-command` or equivalent slash command
- [x] Task 3: Ensure app_mention or slash command works (AC: #5)
  - [x] If manifest lacks `app_mention` in bot_events: add it and reinstall app
  - [x] Add minimal `app_mention` listener if needed (e.g., reply "Sidekick is ready")
  - [x] Test in Slack: slash command and/or @mention
- [x] Task 4: Verify Ruff and pytest (AC: #6)
  - [x] Run `ruff check .` and `ruff format .`
  - [x] Run `pytest .` and confirm tests pass
  - [x] Confirm pyproject.toml: ruff line-length=125, exclude=[".venv","venv"], quote-style="double"; pytest testpaths=["tests"]

## Dev Notes

### Developer Context

**Epic 1 objective:** Establish bot foundation—Bolt runs, receives Slack events, has skeleton tools and logging. Enables all subsequent epics (Discovery, New Initiative, Status notifications).

**Story placement:** First story. No previous story or codebase to preserve. No AgentCore, Jira, or Confluence integrations yet—pure Bolt scaffold.

**Critical constraint:** Use the exact Slack CLI template. Do NOT clone the repo manually or use a different starter—architecture explicitly specifies `slack create ... --template slack-samples/bolt-python-starter-template`. [Source: architecture.md#Starter Template Evaluation]

**Naming:** Project output is `sidekick-slack-bot`. If workspace root is `sidekick`, run create from parent dir to get `sidekick-slack-bot/` sibling, or create inside to get `sidekick/sidekick-slack-bot/`. Architecture's final structure uses `sidekick/` at root; this story just gets the scaffold—restructure happens in Story 1.2.

### Project Structure Notes

**Bolt starter layout (do not alter in this story):**
```
app.py
listeners/
  __init__.py          # register_listeners(app)
  actions/
  commands/
  events/
  messages/
  shortcuts/
  views/
manifest.json
pyproject.toml
requirements.txt
tests/
```

**Ruff config (from starter):** line-length=125, exclude=[".venv","venv"], quote-style="double" [Source: architecture.md#Format Patterns]

**Pytest config:** testpaths=["tests"], log to logs/pytest.log. Create `logs/` if missing.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Runtime** | Python 3.7+ |
| **Bolt** | slack-bolt (starter uses 1.27.0; use latest stable) |
| **Linting** | Ruff |
| **Testing** | pytest |
| **Socket Mode** | Required—no ngrok for local dev |
| **Env vars** | SLACK_BOT_TOKEN, SLACK_APP_TOKEN |

**Manifest:** Ensure `socket_mode_enabled: true`. Starter's manifest.json already includes this. OAuth scopes: channels:history, chat:write, commands. Add `app_mention` to bot_events if AC requires @mention response.

**Slack CLI:** If `slack create` prompts for template choice (Bolt JS vs Python), the `--template` flag should bypass. If not, select Bolt for Python. Per Slack CLI docs, Bolt Python projects require manual `pip install -r requirements.txt`. [Source: slack-cli/docs]

### Architecture Compliance

- **Thin app.py:** Entry point only; listeners registered via `register_listeners(app)`. [Source: architecture.md#Structure Patterns]
- **Listeners:** Subdirs by Slack feature (actions, commands, events, messages, shortcuts, views); each has `register(app)`. [Source: architecture.md#Naming Patterns]
- **PEP 8:** snake_case for functions/variables, CapWords for classes. [Source: architecture.md#Naming Patterns]
- **Ack rule:** Call `ack()` within 3 seconds in listeners (NFR5). Starter's sample_command does this. [Source: architecture.md#Communication Patterns]

### Library/Framework Requirements

- **slack-bolt:** Bolt for Python. Do not substitute with slack_sdk alone or Bolt for JavaScript.
- **Ruff:** Linter and formatter. Do not use pylint/flake8/black—architecture mandates Ruff. [Source: architecture.md#Linting]
- **pytest:** Unit tests. Starter configures testpaths and log file.

### File Structure Requirements

- Do not add `config/`, `tools/`, or `flows/` in this story—Story 1.2 adds those.
- Do not add Jira/Confluence clients—Story 1.3.
- Do not add CloudWatch/structured logging—Story 1.4.
- Keep changes minimal: run create, verify, optionally add app_mention listener.

### Testing Requirements

- Run `pytest .` before marking done.
- Starter may include placeholder tests—ensure they pass.
- No new test files required unless adding app_mention (then add a simple test).

### References

- [Source: epics.md#Story 1.1]
- [Source: architecture.md#Starter Template Evaluation, Implementation Patterns, Project Structure]
- [Source: ai-internal-enablement-slack-bot-prd.md#NFR5]
- [Source: ux-design-specification.md#Platform Strategy - 3s ack]
- Bolt starter: https://github.com/slack-samples/bolt-python-starter-template
- Slack CLI: https://docs.slack.dev/tools/slack-cli
- Bolt Python: https://github.com/slackapi/bolt-python

## Dev Agent Record

### Agent Model Used

Composer (Cursor)

### Debug Log References

### Completion Notes List

- Scaffold created via `slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template` at `sidekick-slack-bot/`
- Created `logs/` for pytest log path
- Added `app_mention` to manifest bot_events and implemented `listeners/events/app_mention.py` (reply: "Sidekick is ready")
- Added `tests/listeners/events/test_app_mention.py` for app_mention listener
- All 15 tests pass; Ruff check and format pass
- [Code Review 2026-02-18] Fixed E402 (app.py import order), app_mention try/except + reduced logging, added .slack/ to .gitignore, added test_say_exception

### File List

**New (scaffold + modifications):**
- sidekick-slack-bot/.gitignore
- sidekick-slack-bot/.slack/config.json
- sidekick-slack-bot/.slack/hooks.json
- sidekick-slack-bot/LICENSE
- sidekick-slack-bot/README.md
- sidekick-slack-bot/app.py
- sidekick-slack-bot/app_oauth.py
- sidekick-slack-bot/listeners/__init__.py
- sidekick-slack-bot/listeners/actions/__init__.py
- sidekick-slack-bot/listeners/actions/sample_action.py
- sidekick-slack-bot/listeners/commands/__init__.py
- sidekick-slack-bot/listeners/commands/sample_command.py
- sidekick-slack-bot/listeners/events/__init__.py
- sidekick-slack-bot/listeners/events/app_home_opened.py
- sidekick-slack-bot/listeners/events/app_mention.py
- sidekick-slack-bot/listeners/messages/__init__.py
- sidekick-slack-bot/listeners/messages/sample_message.py
- sidekick-slack-bot/listeners/shortcuts/__init__.py
- sidekick-slack-bot/listeners/shortcuts/sample_shortcut.py
- sidekick-slack-bot/listeners/views/__init__.py
- sidekick-slack-bot/listeners/views/sample_view.py
- sidekick-slack-bot/manifest.json
- sidekick-slack-bot/pyproject.toml
- sidekick-slack-bot/requirements.txt
- sidekick-slack-bot/tests/__init__.py
- sidekick-slack-bot/tests/listeners/actions/test_sample_action.py
- sidekick-slack-bot/tests/listeners/commands/test_sample_commands.py
- sidekick-slack-bot/tests/listeners/events/test_app_home_opened.py
- sidekick-slack-bot/tests/listeners/events/test_app_mention.py
- sidekick-slack-bot/tests/listeners/messages/test_sample_message.py
- sidekick-slack-bot/tests/listeners/shortcuts/test_sample_shortcut.py
- sidekick-slack-bot/tests/listeners/views/test_sample_view.py

## Change Log

- 2026-02-17: Story 1.1 complete. Created Bolt Python scaffold via Slack CLI, added app_mention listener, Ruff/pytest verified.
- 2026-02-18: Code review fixes. E402 import order in app.py, app_mention error handling and logging, .slack/ in .gitignore, test_say_exception added.
