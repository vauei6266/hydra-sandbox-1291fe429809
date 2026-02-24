# Story 3.1: New Initiative Flow Entry and Free-Text Prompt

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to trigger "New Initiative" and provide a short description in free text,
so that I can request a new tool or project with minimal friction (FR4).

## Acceptance Criteria

1. **Given** the bot is installed
   **When** I use the "New Initiative" shortcut or equivalent entry
   **Then** the bot asks for a short description (e.g., "Describe your initiative in a few sentences")

2. **And** I can submit free text (message or modal input)

3. **And** the bot acknowledges with "Analyzing… Checking for similar initiatives…"

4. **And** thread_ts is used for multi-turn flow

5. **And** the handler acks within 3 seconds

## Tasks / Subtasks

- [x] Task 1: Add New Initiative shortcut to manifest and create handler (AC: #1, #5)
  - [x] Add shortcut to manifest.json: `{"name":"New Initiative","type":"global","callback_id":"new_initiative_shortcut","description":"Request a new internal tool or project"}`
  - [x] Create `listeners/shortcuts/new_initiative.py` with `new_initiative_shortcut_callback`
  - [x] Handler must call `ack()` immediately (within 3 seconds)
  - [x] Register shortcut in `listeners/shortcuts/__init__.py`
  - [x] Follow Discovery shortcut pattern: open modal via `client.views_open(trigger_id=..., view={...})`

- [x] Task 2: Design modal for free-text description (AC: #1, #2)
  - [x] Modal title: "New Initiative"
  - [x] Input block: `plain_text_input` (multiline) with placeholder "e.g., I need a tool to manage feature flags across services"
  - [x] Label: "Describe your initiative in a few sentences"
  - [x] Optional: channel/conversation select for "Post confirmation to" (like Discovery)
  - [x] Submit button: "Submit"

- [x] Task 3: Create view handler for modal submission (AC: #3, #4)
  - [x] Create `listeners/views/initiative_form.py` (or add to existing views module)
  - [x] Handle `view_submission` for callback_id `new_initiative_view`
  - [x] Extract description from modal state
  - [x] Post ephemeral or channel message: "Analyzing… Checking for similar initiatives…"
  - [x] Use thread_ts from posted message for multi-turn continuity (Stories 3.2–3.4 will post dedup/confirmation in same thread)
  - [x] Use DM or selected channel (same pattern as discovery_view)
  - [x] Audit log: `nl_extraction` or `search` action, status=started

- [x] Task 4: Create flow stub for New Initiative orchestration (AC: #3, #4)
  - [x] Create `flows/new_initiative.py` with `run_new_initiative_async(description, user_id, channel_id, thread_ts, client)`
  - [x] For Story 3.1: flow posts ack only; actual analysis/dedup wired in 3.2, ticket creation in 3.3
  - [x] Use threading pattern from `flows/discovery.run_discovery_async` for long work
  - [x] Store description in flow context for future stories (3.2 will call dedup, 3.3 will extract and create)
  - [x] Placeholder response in thread: "Analyzing… Checking for similar initiatives…" (or similar)

- [x] Task 5: Add tests (AC: all)
  - [x] Test shortcut handler: ack called, views_open called with correct modal structure
  - [x] Test view handler: extracts description, posts ack message, invokes flow
  - [x] Test ack compliance: all handlers call ack() before 3s (reuse test_ack_compliance pattern)
  - [x] Run pytest; all existing tests pass
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 3 objective:** Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation. Story 3.1 is the entry point—trigger and capture. Stories 3.2 (dedup), 3.3 (extraction + ticket creation), and 3.4 (confirmation block) build on this.

**Story placement:** First story in Epic 3. No previous story within Epic 3. Epic 2 (Discovery) provides the closest pattern: shortcut → modal → view submit → flow.

**FRs covered:** FR4 (trigger New Initiative; ask for description; optional prompts).

**Critical constraint:** Do NOT implement dedup check, extraction, or ticket creation. That is 3.2 and 3.3. This story only adds entry + capture + ack message.

**Critical constraint — Ack within 3s:** Bolt requires `ack()` before any long work. Shortcut and view handlers must ack immediately. Defer flow work to async thread (like Discovery).

### Project Structure Notes

**Target changes (from architecture.md and Story 2.x patterns):**

```
sidekick-slack-bot/
├── manifest.json                              # MODIFY: add New Initiative shortcut
├── listeners/
│   ├── shortcuts/
│   │   ├── __init__.py                        # MODIFY: register new_initiative
│   │   └── new_initiative.py                  # NEW: shortcut handler
│   └── views/
│       ├── __init__.py                        # MODIFY: register initiative_form
│       └── initiative_form.py                 # NEW: modal submit handler
├── flows/
│   └── new_initiative.py                      # NEW: flow orchestration stub
├── tests/
│   ├── listeners/
│   │   ├── shortcuts/
│   │   │   └── test_new_initiative_shortcut.py # NEW
│   │   └── views/
│   │       └── test_initiative_form.py         # NEW
│   └── flows/
│       └── test_new_initiative.py             # NEW (stub tests)
```

**Alignment with architecture.md:** Architecture specifies `listeners/shortcuts/new_initiative.py`, `listeners/views/initiative_form.py`, `flows/new_initiative.py`. [Source: architecture.md#Requirements to Structure Mapping]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Shortcut** | Global shortcut "New Initiative"; callback_id `new_initiative_shortcut` |
| **Modal** | views_open with plain_text_input (multiline); callback_id `new_initiative_view` |
| **Ack** | ack() in shortcut and view handlers before any async work |
| **Flow** | run_new_initiative_async pattern like run_discovery_async; threading for deferred work |
| **Ack message** | "Analyzing… Checking for similar initiatives…" per UX (progress indicator) |
| **thread_ts** | Post ack to channel/DM; use returned message ts as thread_ts for multi-turn |
| **Audit** | audit_log with action=nl_extraction or search, status=started |
| **Error handling** | Try/except at handler boundaries; fallback message to user on failure |

### Architecture Compliance

- **Listener structure:** Bolt starter pattern. shortcuts/ and views/ per architecture. [Source: architecture.md#Structure Patterns]
- **Ack within 3s:** Mandatory. Use lazy listener or ack-then-async pattern. [Source: architecture.md#Communication Patterns]
- **thread_ts:** Slack thread_ts = session ID for multi-turn. [Source: architecture.md#Communication Patterns]
- **Progress indicators:** "Analyzing…" per UX. [Source: ux-design-specification.md#New Initiative Request Flow]
- **Structured logging:** audit_log in handlers. [Source: architecture.md#Format Patterns]

### Library/Framework Requirements

- **slack_bolt:** Already in project. `app.shortcut("new_initiative_shortcut")`, `app.view("new_initiative_view")`.
- **views_open:** Same pattern as `listeners/shortcuts/discovery.py`. Modal with blocks.
- **plain_text_input:** Use `multiline: true` for free-text description.
- **chat_postMessage:** Post ack; capture `resp["ts"]` for thread_ts.
- **Do NOT add:** New dependencies.

### File Structure Requirements

- **Create:** `listeners/shortcuts/new_initiative.py`, `listeners/views/initiative_form.py`, `flows/new_initiative.py`, corresponding tests
- **Modify:** `manifest.json`, `listeners/shortcuts/__init__.py`, `listeners/views/__init__.py`
- **Do NOT create:** Jira/Confluence integration for this story (3.2, 3.3)
- **Do NOT modify:** `tools/jira/`, `tools/confluence/`, `flows/discovery.py`, `flows/blocks/`

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass + new tests.
- **Test shortcut:** Mock body with trigger_id; assert ack() called, views_open called with modal containing plain_text_input.
- **Test view handler:** Mock view submission with description; assert ack(), chat_postMessage with "Analyzing…", run_new_initiative_async invoked.
- **Ack compliance:** Ensure new handlers are covered by test_ack_compliance or equivalent.
- Run ruff check and format.

### Previous Story Intelligence

**From Story 2.4 (Discovery Results) — DONE:**
- Discovery uses shortcut → modal → view submit → run_discovery_async.
- `listeners/shortcuts/discovery.py`: ack(), audit_log, views_open with modal. Pattern to replicate.
- `listeners/views/discovery_view.py`: ack(), extract values from view state, chat_postMessage, run_discovery_async.
- Channel select: `conversations_select` with default_to_current_conversation; fallback to DM if not selected.
- Error handling: try/except, fallback chat_postMessage to user on failure.
- thread_ts from first chat_postMessage response for multi-turn.

**From Story 2.1 (Discovery Flow Entry Points):**
- Entry via shortcut, slash command, @mention. For 3.1 we focus on shortcut (manifest + handler); slash/mention can be added in future if needed.
- Handler defers long work to lazy listener or async task. Discovery uses threading.

### Latest Tech Information

**Slack Block Kit — Modals:**
- `views_open` requires `trigger_id` from shortcut/action.
- Modal blocks: `input` with `plain_text_input` element. Use `multiline: true` for paragraph input.
- View submission: `view_submission` event; extract values from `view["state"]["values"]` by block_id and action_id.
- Modal max 10 blocks; keep simple for 3.1.

**Slack API — views.open:**
- [Slack API views.open](https://api.slack.com/methods/views.open)
- callback_id used to route view_submission to correct handler.

### Project Context Reference

- No project-context.md found. Rely on architecture.md, epics.md, PRD, UX Design Specification.

### References

- [Source: epics.md#Story 3.1 — New Initiative Flow Entry and Free-Text Prompt]
- [Source: architecture.md#Requirements to Structure Mapping — New Initiative Request Flow]
- [Source: ux-design-specification.md#New Initiative Request Flow — steps 1-5]
- [Source: ux-design-specification.md#Design Direction — New Initiative confirmation → Expanded]
- [Source: 2-4-discovery-results-and-block-kit-response.md — shortcut, view, flow patterns]
- [Source: listeners/shortcuts/discovery.py — shortcut handler pattern]
- [Source: listeners/views/discovery_view.py — view submit pattern]
- [Source: manifest.json — shortcut registration]

## Dev Agent Record

### Agent Model Used

AI code review (Cursor)

### Debug Log References

### Completion Notes List

- Implemented New Initiative flow entry: global shortcut, modal with multiline free-text input, channel select (optional), view handler that posts "Analyzing… Checking for similar initiatives…" and invokes run_new_initiative_async. Flow stub uses threading pattern; view handler posts ack before async work. All handlers call ack() within 3s. Audit log with nl_extraction. 126 tests pass; ruff check and format run.
- Code review (2026-02-19): Fixed empty-description validation (ack with response_action=errors), KeyError-safe view state extraction, shortcut ephemeral fallback on views_open failure, removed redundant flow audit_log, added min_length to modal, clarified fallback_user_id naming. 131 tests pass.

### File List

**New:**
- sidekick-slack-bot/listeners/shortcuts/new_initiative.py
- sidekick-slack-bot/listeners/views/initiative_form.py
- sidekick-slack-bot/flows/new_initiative.py
- sidekick-slack-bot/tests/listeners/shortcuts/test_new_initiative_shortcut.py
- sidekick-slack-bot/tests/listeners/views/test_initiative_form.py
- sidekick-slack-bot/tests/flows/test_new_initiative.py

**Modified:**
- sidekick-slack-bot/manifest.json
- sidekick-slack-bot/listeners/shortcuts/__init__.py
- sidekick-slack-bot/listeners/views/__init__.py
- sidekick-slack-bot/tests/listeners/test_ack_compliance.py

### Senior Developer Review (AI)

**Reviewer:** ai-experience on 2026-02-19

**Findings addressed:**
- Empty description validation: ack with `response_action="errors"` when empty/whitespace
- KeyError-safe view state extraction via `.get()` chain
- Shortcut ephemeral fallback when views_open fails (channel context available)
- Removed redundant audit_log "started" from flow stub
- Added min_length: 1 to plain_text_input
- Renamed fallback_user → fallback_user_id for clarity
- Added test_validates_empty_description

**Outcome:** Approved — all HIGH and MEDIUM issues fixed.

### Change Log

- 2026-02-19: Story 3.1 implemented — New Initiative shortcut, modal, view handler, flow stub; tests and ack compliance added.
- 2026-02-19: Code review fixes applied — validation, robustness, error handling, tests.
