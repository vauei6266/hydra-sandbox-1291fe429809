# Story 5.3: Guided Prompts for New Initiative

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want the bot to optionally guide me with prompts aligned to Jira fields when extraction is incomplete,
so that I can provide missing information without filling a long form (FR4).

## Acceptance Criteria

1. **Given** I have submitted a description in the New Initiative flow (Story 3.1)
   **When** extraction returns missing or low-confidence fields (e.g., Cross-team Impact, Tool/Project Type)
   **Then** the bot may ask a follow-up question aligned to that Jira field (e.g., "Is this single team or multi-team?")

2. **And** prompts are conversational and minimal; no long modal forms

3. **And** the flow remains in thread; thread_ts used for multi-turn context

4. **And** after clarification (or user skips), ticket creation proceeds (Story 3.3)

5. **And** guided prompts are optional; free-text-only path still works

## Tasks / Subtasks

- [x] Task 1: Extraction confidence/missing detection (AC: #1)
  - [x] Extend ExtractedInitiative or extraction result to indicate missing/low-confidence fields
  - [x] Define which fields are "guideable" (cross_team_impact, tool_project_type, owning_team per epics)
  - [x] Extraction returns structured result with field-level confidence or missing list

- [x] Task 2: Guided prompt orchestration in flow (AC: #1, #2, #3, #4)
  - [x] After extraction, if missing/low-confidence fields exist, post conversational prompt in thread
  - [x] Map Jira field → human-friendly question (e.g., cross_team_impact → "Is this single team or multi-team?")
  - [x] Use thread_ts for multi-turn; store pending state (description, partial extraction, field to clarify)
  - [x] User reply or "Skip" → merge clarification into extraction and proceed to ticket creation

- [x] Task 3: Message handler for clarification replies (AC: #3, #4)
  - [x] Register handler for messages in New Initiative thread (thread_ts + context)
  - [x] Parse user reply; update extraction with clarified value; proceed to run_ticket_creation
  - [x] "Skip" or equivalent → proceed with current extraction (leave field empty or default)

- [x] Task 4: Preserve free-text-only path (AC: #5)
  - [x] When extraction has no missing fields (or all fields present), skip guided prompts
  - [x] Flow proceeds directly to dedup → ticket creation as today
  - [x] No regression to existing Story 3.1–3.4 behavior

- [x] Task 5: Tests (AC: all)
  - [x] Test extraction with missing fields → guided prompt posted
  - [x] Test extraction with all fields → no prompt, proceeds to create
  - [x] Test clarification reply → extraction updated, ticket created
  - [x] Test skip → proceeds with partial extraction
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.3 adds **guided prompts** so when NL extraction returns missing or low-confidence fields (e.g., Cross-team Impact, Tool/Project Type), the bot optionally asks a follow-up question aligned to that Jira field—conversational and minimal, no long modal forms. FR4: "Bot asks for short free-text description and optionally guides with prompts aligned to Jira fields."

**Story placement:** Third story in Epic 5. Depends on Story 3.1 (New Initiative flow entry), Story 3.3 (NL extraction + ticket creation). Previous stories 5.1 (Reporter) and 5.2 (Green stack URLs) are unrelated; no code overlap. Story 5.3 modifies the New Initiative flow between extraction and ticket creation.

**FRs covered:** FR4 (guided prompts when extraction incomplete).

**Critical constraint:** Guided prompts are **optional**. Free-text-only path must still work—when extraction succeeds with all fields, flow proceeds directly to ticket creation without any prompts. Do not add mandatory steps.

### Implementation Approach (CRITICAL)

**Current flow (Story 3.1–3.4):**
1. User submits description via modal (new_initiative_view)
2. initiative_form posts "Analyzing…" in thread, calls run_new_initiative_async
3. run_new_initiative: dedup search → if no strong match, run_ticket_creation
4. run_ticket_creation: extract_initiative → create Jira ticket → post confirmation

**Target flow with guided prompts:**
1. Same entry (modal → "Analyzing…" → run_new_initiative)
2. After dedup (no strong match), run_ticket_creation is invoked
3. **NEW:** In ticket_creation (or new orchestration layer), after extract_initiative:
   - If extraction returns missing/low-confidence fields → post guided prompt in thread (e.g., "Is this single team or multi-team?")
   - Store pending state: description, partial extraction, field_to_clarify, thread_ts, channel_id, user_id
   - Register or use existing message handler for replies in that thread
4. User replies with answer or "Skip" → merge clarification into extraction, proceed to create ticket
5. If no missing fields → proceed as today (no prompt)

**State storage:** Use in-memory dict keyed by (channel_id, thread_ts) or (user_id, thread_ts). Architecture: AgentCore memory for session/state—but for MVP, simple in-memory is acceptable if documented. No separate DB. [Source: architecture.md#Data Architecture]

**Guideable fields (from epics):** cross_team_impact, tool_project_type, owning_team. Summary and problem_statement are required for ticket creation; if missing, current flow already posts "Could not extract info. Please try rephrasing."—no guided prompt for total extraction failure.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   ├── new_initiative.py           # OPTIONAL: minor changes if orchestration moves
│   ├── ticket_creation.py          # MODIFY: add guided-prompt branch after extraction
│   └── guided_prompts.py           # NEW: prompt text, field→question mapping, state
├── listeners/
│   └── messages/
│       └── initiative_clarification.py  # NEW: handle reply in thread (or extend existing)
├── tools/
│   └── extraction/
│       └── extractor.py            # MODIFY: return confidence/missing per field (when LLM implemented)
└── tests/
    ├── flows/
    │   └── test_ticket_creation.py # MODIFY: add guided-prompt paths
    └── listeners/
        └── messages/
            └── test_initiative_clarification.py  # NEW
```

**Alignment with architecture.md:** flows/ for orchestration; listeners/messages for Slack message handlers. [Source: architecture.md#New Initiative Request Flow]. thread_ts = session ID for multi-turn. [Source: architecture.md#Communication Patterns]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Extraction result** | Extend ExtractedInitiative or return wrapper with `missing_fields: list[str]` or `field_confidence: dict[str, float]`. When extractor is stub (returns None), guided prompts are skipped—no change to current behavior. |
| **Guideable fields** | cross_team_impact, tool_project_type, owning_team. Map to Jira custom fields per createmeta. |
| **Prompt text** | Conversational, minimal. Examples: "Is this single team or multi-team?" (cross_team_impact), "What type of tool or project is this?" (tool_project_type), "Which team will own this?" (owning_team). |
| **Skip option** | Block Kit actions: "Skip" button or user can reply "skip". Proceed with current extraction (field stays empty or default). |
| **State** | In-memory: `{(channel_id, thread_ts): {description, extracted, field_to_clarify, ...}}`. TTL or cleanup after completion. AgentCore memory optional for persistence. |
| **Ack within 3s** | Message handler for clarification reply must ack() within 3 seconds; defer long work (merge, create) to lazy listener or async. [Source: architecture.md#Bolt listener rules] |

### Architecture Compliance

- **Multi-turn flow:** thread_ts used for context. [Source: architecture.md#Communication Patterns]
- **Conversational UX:** Minimal input, progressive disclosure, friendly tone. [Source: architecture.md#NFR4]
- **No long modal forms:** Prompts are in-thread messages, not modals. [Source: epics.md#Story 5.3]
- **AgentCore memory:** Session/state via AgentCore; in-memory acceptable for MVP. [Source: architecture.md#Data Architecture]

### Library/Framework Requirements

- **Slack Bolt:** message() listener with channel+thread_ts filter for clarification replies. Use `thread_ts` to scope to New Initiative thread.
- **Block Kit:** Section block for prompt text; actions block for "Skip" button. Follow structure: section → context → divider → actions. [Source: architecture.md#Block Kit]
- **Existing:** tools/extraction/extractor, flows/ticket_creation, flows/new_initiative—no new frameworks.

### File Structure Requirements

- **Modify:** flows/ticket_creation.py (add guided-prompt branch), tools/extraction/extractor.py (extend result when LLM implemented)
- **Create:** flows/guided_prompts.py (orchestration, field→question map), listeners/messages/initiative_clarification.py (reply handler)
- **Do NOT modify:** listeners/shortcuts/new_initiative.py, listeners/views/initiative_form.py (entry points)—unless minimal changes for state passing

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test guided prompt path:** Mock extraction with missing_fields; assert prompt posted in thread with correct question.
- **Test no-prompt path:** Mock extraction with all fields; assert no prompt, proceeds to create.
- **Test clarification reply:** Mock message in thread; assert extraction updated, ticket created with clarified value.
- **Test skip:** Assert proceeds with partial extraction, ticket created.
- **Test extraction failure (None):** Assert "Could not extract info" path unchanged—no guided prompt.
- Ruff check and format.

### Previous Story Intelligence

**From Story 5.2 (Green Stack Production URLs):**
- config/green_stack.py, flows/status_notify.py. No overlap with New Initiative flow.

**From Story 5.1 (Reporter Field on Ticket):**
- tools/user_mapping.py, flows/ticket_creation.py, tools/jira/client.py. ticket_creation already has extract → create flow. Add guided-prompt branch between extract and create.

**From Story 3.3 (NL Extraction and Jira Ticket Creation):**
- extract_initiative(description) returns ExtractedInitiative or None. ExtractedInitiative: summary, problem_statement, description, tech_stack, cross_team_impact, tool_project_type, owning_team. ticket_creation uses these for Jira create_issue and custom_fields. Extractor is currently stub (returns None); tests mock it.

**From Story 3.1 (New Initiative Flow Entry):**
- Modal for description; initiative_form posts "Analyzing…" in thread, gets thread_ts, calls run_new_initiative_async. thread_ts is the session identifier for multi-turn.

**From Story 3.2 (Deduplication):**
- run_new_initiative does dedup first; only if no strong match does it call run_ticket_creation. Guided prompts happen inside ticket_creation flow (after dedup, before create).

### Latest Tech Information

**Slack Bolt message listener:**
- `@app.message("pattern")` or `message()` with middleware to filter by channel/thread.
- Use `context["channel_id"]`, `context["thread_ts"]` to identify thread. Match thread_ts to pending state.
- ack() within 3s; use lazy listener for async work.

**Block Kit actions:**
- `"type": "actions"`, `"elements": [{"type": "button", "text": {"type": "plain_text", "text": "Skip"}, "action_id": "skip_clarification"}]`
- Button clicks go to actions handler; "Skip" can also be detected from message text if user types "skip".

**Jira custom fields (from ticket_creation):**
- cross_team_impact, tool_project_type, owning_team mapped via jira._build_custom_fields(projects, ...). Values must match Jira createmeta options.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- FR4: "Bot asks for short free-text description and optionally guides with prompts aligned to Jira fields." [Source: epics.md#Additional Requirements]
- Architecture: "Free-text input with optional guided prompts." [Source: architecture.md#New Initiative Request Flow]

### References

- [Source: epics.md#Story 5.3 — Guided Prompts for New Initiative]
- [Source: architecture.md#Communication Patterns — thread_ts, multi-turn]
- [Source: architecture.md#NFR4 — Conversational UX, minimal input]
- [Source: flows/ticket_creation.py — extract → create flow]
- [Source: flows/new_initiative.py — dedup → ticket_creation]
- [Source: tools/extraction/extractor.py — ExtractedInitiative schema]
- [Source: listeners/views/initiative_form.py — modal submit, thread_ts]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented guided prompts for New Initiative flow (Story 5.3). When extraction returns missing/low-confidence guideable fields (cross_team_impact, tool_project_type, owning_team), the bot posts a conversational prompt in thread with Skip button. User can reply with clarification or skip; flow proceeds to ticket creation. Free-text-only path preserved when no missing fields. In-memory state keyed by (channel_id, thread_ts). All tests pass; ruff check and format applied.

### File List

- sidekick-slack-bot/tools/extraction/extractor.py (modified)
- sidekick-slack-bot/tools/extraction/__init__.py (modified)
- sidekick-slack-bot/flows/ticket_creation.py (modified)
- sidekick-slack-bot/flows/guided_prompts.py (new)
- sidekick-slack-bot/flows/blocks/guided_prompt.py (new)
- sidekick-slack-bot/listeners/messages/initiative_clarification.py (new)
- sidekick-slack-bot/listeners/messages/__init__.py (modified)
- sidekick-slack-bot/listeners/actions/initiative_actions.py (modified)
- sidekick-slack-bot/listeners/actions/__init__.py (modified)
- sidekick-slack-bot/config/logging.py (modified)
- sidekick-slack-bot/tests/flows/test_ticket_creation.py (modified)
- sidekick-slack-bot/tests/flows/test_guided_prompts.py (new)
- sidekick-slack-bot/tests/flows/blocks/test_guided_prompt.py (new)
- sidekick-slack-bot/tests/listeners/actions/test_initiative_actions.py (modified)
- sidekick-slack-bot/tests/listeners/messages/test_initiative_clarification.py (new)

### Change Log

- 2026-02-22: Story 5.3 created via create-story workflow. Guided prompts for New Initiative when extraction returns missing/low-confidence fields.
- 2026-02-22: Story 5.3 implementation complete. ExtractionResult, guided prompts, message handler, Skip action, tests.
- 2026-02-22: Code review fixes. Skip handler uses get_pending_state (avoids JSON truncation); correct thread_ts; "Creating ticket…" when extraction_result; user verification for clarification; TTL for pending state; test_initiative_clarification.py added.

### Senior Developer Review (AI)

**Review date:** 2026-02-22

**Issues fixed (8 HIGH/MEDIUM):**
1. Skip button: Use get_pending_state instead of button value; correct message.thread_ts for thread context
2. Post "Creating ticket…" when extraction_result provided (immediate feedback)
3. User verification: Only initiator can provide clarification
4. Pending state TTL (30 min) and eviction on get
5. test_initiative_clarification.py created (matcher, skip, clarification, wrong-user, no-state)
6. extract_initiative docstring for LLM implementation pattern
7. Minimal context_value for Skip button (avoids truncation)
