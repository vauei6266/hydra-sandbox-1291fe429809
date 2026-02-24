# Story 5.4: Feedback (Thumbs Up/Down) on Linking

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to give lightweight feedback on auto-linked initiatives (thumbs up/down, "not relevant"),
so that the bot can improve linking over time and I can correct mistakes (Architecture).

## Acceptance Criteria

1. **Given** the bot surfaces related initiatives (e.g., in ticket confirmation, discovery results, approval message)
   **When** I view a linked initiative
   **Then** I can optionally react with thumbs up, thumbs down, or "not relevant"

2. **And** feedback is captured and logged (action, actor_id, resource_id, initiative_key)

3. **And** feedback does not block the flow; it is asynchronous

4. **And** Block Kit includes action buttons for feedback where appropriate

5. **And** feedback storage is defined (e.g., CloudWatch structured log or future feedback store)

## Tasks / Subtasks

- [x] Task 1: Audit schema and feedback action types (AC: #2, #5)
  - [x] Extend AuditAction in config/logging.py with feedback types (e.g., linking_feedback_thumbs_up, linking_feedback_thumbs_down, linking_feedback_not_relevant)
  - [x] Document feedback storage: CloudWatch structured log per architecture (no separate DB)

- [x] Task 2: Feedback block component (AC: #1, #4)
  - [x] Create flows/blocks/feedback_buttons.py (or extend existing block builders)
  - [x] Build inline feedback buttons: 👍 Thumbs up, 👎 Thumbs down, "Not relevant"
  - [x] Use action_id pattern: linking_feedback_{initiative_key}_{value} (value: thumbs_up, thumbs_down, not_relevant)
  - [x] Follow Block Kit structure: section → context → divider → actions

- [x] Task 3: Integrate feedback buttons into block builders (AC: #1, #4)
  - [x] ticket_confirmation.py: Add feedback buttons per related initiative (or per block when multiple)
  - [x] approval_notification.py: Add feedback buttons for related initiatives
  - [x] rejection_notification.py: Add feedback buttons for suggested alternatives
  - [x] discovery_result.py: Add feedback buttons for discovery initiatives
  - [x] Consider UX: compact vs expanded—feedback may be inline or in context block

- [x] Task 4: Feedback action handler (AC: #2, #3)
  - [x] Create listeners/actions/feedback_actions.py (or extend initiative_actions)
  - [x] Register handler for action_id pattern linking_feedback_*
  - [x] Parse initiative_key and value from action_id
  - [x] Call audit_log with action, actor_id=user_id, resource_id=initiative_key, status=value
  - [x] ack() within 3 seconds; feedback is fire-and-forget (no response needed)

- [x] Task 5: Tests (AC: all)
  - [x] Test feedback block structure and action_ids
  - [x] Test feedback handler logs correct audit event
  - [x] Test integration: ticket_confirmation, approval_notification with feedback buttons
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.4 adds **lightweight feedback** on auto-linked initiatives so users can correct linking mistakes. Architecture: "Consider lightweight feedback (thumbs up/down, 'not relevant') for user correction of auto-linking."

**Story placement:** Fourth story in Epic 5. Depends on Stories 3.4 (ticket confirmation), 4.2 (approval), 4.3 (rejection), 2.4 (discovery results)—all surface related initiatives. No code overlap with 5.1–5.3.

**FRs covered:** Architecture gap (Initiative Linking—user feedback for auto-linking improvement).

**Critical constraint:** Feedback is **optional and asynchronous**. It must not block any flow. User can ignore feedback UI entirely.

### Implementation Approach (CRITICAL)

**Where related initiatives are surfaced (MUST add feedback UI):**
1. **flows/blocks/ticket_confirmation.py** — Related initiatives in context block (lines 70–84). Add feedback buttons per initiative or grouped.
2. **flows/blocks/approval_notification.py** — Related initiatives with overlap flag (lines 88–102). Add feedback per initiative.
3. **flows/blocks/rejection_notification.py** — Suggested alternatives (related_initiatives, lines 61–87). Add feedback.
4. **flows/blocks/discovery_result.py** — Discovery results with "View {key}" buttons (lines 31–37). Add feedback for each initiative.

**Feedback flow:**
1. User sees related initiative link + feedback buttons (👍 👎 Not relevant)
2. User clicks button → action handler fires
3. Handler: ack() immediately, audit_log(action=linking_feedback_*, actor_id=user_id, resource_id=initiative_key, status=thumbs_up|thumbs_down|not_relevant)
4. No response to user; feedback is fire-and-forget

**Action ID design:** Slack action_id has 255-char limit. Use compact format: `linking_feedback_{key}_{value}`. For Jira keys like AIPO-123: `linking_feedback_AIPO-123_thumbs_up`. If key contains chars invalid in action_id, sanitize (e.g., replace `-` with `_`).

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── config/
│   └── logging.py                  # MODIFY: add feedback audit actions
├── flows/
│   └── blocks/
│       ├── ticket_confirmation.py  # MODIFY: add feedback buttons
│       ├── approval_notification.py # MODIFY: add feedback buttons
│       ├── rejection_notification.py # MODIFY: add feedback buttons
│       ├── discovery_result.py    # MODIFY: add feedback buttons
│       └── feedback_buttons.py    # NEW: build feedback button block(s)
├── listeners/
│   └── actions/
│       ├── feedback_actions.py    # NEW: handle linking_feedback_*
│       └── __init__.py            # MODIFY: register feedback handler
└── tests/
    ├── flows/blocks/
    │   ├── test_feedback_buttons.py  # NEW
    │   └── test_ticket_confirmation.py # MODIFY: assert feedback buttons
    └── listeners/actions/
        └── test_feedback_actions.py  # NEW
```

**Alignment with architecture.md:** listeners/actions for button handlers; flows/blocks for Block Kit. [Source: architecture.md#Project Structure]. Audit scope: ticket create, Slack send, search, nl_extraction—extend with feedback. [Source: architecture.md#Audit Scope]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Audit actions** | Add to AuditAction: `linking_feedback_thumbs_up`, `linking_feedback_thumbs_down`, `linking_feedback_not_relevant`. Use audit_log() with actor_id=Slack user_id, resource_id=initiative_key (e.g., AIPO-123), status=action value. |
| **Feedback storage** | CloudWatch structured log via audit_log. No separate DB. Future feedback store can be added later. [Source: epics.md#Story 5.4 AC #5] |
| **Block Kit** | Use ButtonElement (not LinkButtonElement) for feedback—buttons trigger actions. action_id format: `linking_feedback_{initiative_key}_{value}`. Max 5 buttons per actions block (Slack limit). |
| **Slack limits** | Actions block: max 5 elements. If many related initiatives, show feedback for top N or use overflow menu. |
| **Ack within 3s** | Feedback handler must ack() immediately. No async work needed—just log and return. [Source: architecture.md#Bolt listener rules] |

### Architecture Compliance

- **Audit logging:** Extend audit scope with feedback actions. [Source: architecture.md#Audit Scope]
- **Initiative linking:** "Consider lightweight feedback (thumbs up/down, 'not relevant') for user correction of auto-linking." [Source: architecture.md#Requirements Overview]
- **Block Kit:** section → context → divider → actions. [Source: architecture.md#Block Kit]
- **No blocking:** Feedback is asynchronous; does not block any flow. [Source: epics.md#Story 5.4 AC #3]

### Library/Framework Requirements

- **Slack Bolt:** actions handler for block_actions with action_id matching `linking_feedback_*`. Use `ack()` immediately.
- **Block Kit:** ButtonElement with action_id. Text: "👍", "👎", "Not relevant" (or similar). Follow structure: section → context → divider → actions.
- **structlog/audit_log:** Extend AuditAction; call audit_log in handler.

### File Structure Requirements

- **Modify:** config/logging.py (AuditAction), flows/blocks/ticket_confirmation.py, approval_notification.py, rejection_notification.py, discovery_result.py
- **Create:** flows/blocks/feedback_buttons.py, listeners/actions/feedback_actions.py
- **Do NOT modify:** flows/ticket_creation.py, flows/status_notify.py (orchestration)—only block builders and action handlers.

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test feedback block:** Assert correct action_ids, button count, structure.
- **Test feedback handler:** Mock ack, assert audit_log called with correct action, actor_id, resource_id, status.
- **Test integration:** build_ticket_confirmation_blocks with related_initiatives → assert feedback buttons present.
- Ruff check and format.

### Previous Story Intelligence

**From Story 5.3 (Guided Prompts):**
- listeners/actions/initiative_actions.py has action handlers (dedup_view_existing, skip_clarification). Same pattern: block_actions handler, ack() first, parse action_id.
- config/logging.py: AuditAction is a Literal; add new values. audit_log(logger, action=..., actor_id=..., resource_id=..., status=...).
- flows/blocks/guided_prompt.py: Block structure. Use similar pattern for feedback block.

**From Story 3.4 (Ticket Confirmation):**
- build_ticket_confirmation_blocks: related_initiatives list of dicts with key, url. Add feedback buttons after related context or inline.
- MAX_RELATED_DISPLAY = 5. Slack actions block max 5 buttons—if showing feedback per initiative, may need to limit or use overflow.

**From Story 4.2 (Approval Notification):**
- build_approval_notification_blocks: related_initiatives with key, url, potential_overlap. Same pattern for feedback.

**From Story 2.4 (Discovery Results):**
- build_discovery_blocks: initiatives list, "View {key}" LinkButtons. Add feedback ButtonElements alongside or in separate actions block.

### Latest Tech Information

**Slack Block Kit buttons:**
- `ButtonElement(text=PlainTextObject(text="👍"), action_id="linking_feedback_AIPO-123_thumbs_up")` — triggers block_actions
- action_id must be unique per button. For multiple initiatives: `linking_feedback_AIPO-123_thumbs_up`, `linking_feedback_AIPO-456_thumbs_up`, etc.
- Buttons in same block share block_id; use action_id to distinguish.

**Slack action_id constraints:**
- Max 255 characters. AIPO-123 + thumbs_up = ~25 chars. Safe.
- Avoid special chars; use alphanumeric and underscore.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Architecture: "Consider lightweight feedback (thumbs up/down, 'not relevant') for user correction of auto-linking." [Source: architecture.md#Requirements Overview]
- Epics: "User feedback on linking: Lightweight feedback (thumbs up/down, 'not relevant') for user correction of auto-linking." [Source: epics.md#Additional Requirements]

### References

- [Source: epics.md#Story 5.4 — Feedback (Thumbs Up/Down) on Linking]
- [Source: architecture.md#Requirements Overview — Initiative Linking, feedback]
- [Source: architecture.md#Audit Scope — extend with feedback]
- [Source: config/logging.py — AuditAction, audit_log]
- [Source: flows/blocks/ticket_confirmation.py — related_initiatives]
- [Source: flows/blocks/approval_notification.py — related_initiatives]
- [Source: flows/blocks/rejection_notification.py — related_initiatives]
- [Source: flows/blocks/discovery_result.py — initiatives]
- [Source: listeners/actions/initiative_actions.py — action handler pattern]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented feedback (thumbs up/down, not relevant) on linking per AC #1–#5. Extended AuditAction with linking_feedback_thumbs_up, linking_feedback_thumbs_down, linking_feedback_not_relevant. Created flows/blocks/feedback_buttons.py with build_feedback_buttons_block and build_feedback_buttons_for_initiatives. Integrated feedback into ticket_confirmation, approval_notification, rejection_notification, discovery_result. Created listeners/actions/feedback_actions.py with handle_linking_feedback; registered pattern linking_feedback_* in listeners/actions/__init__.py. Handler acks immediately, logs to audit_log (CloudWatch). All 233 tests pass; ruff check and format.
- **Code review fixes (2026-02-22):** Added try/except around audit_log in feedback_actions (architecture compliance). Added action_id truncation for keys exceeding Slack 255-char limit in feedback_buttons. Added tests: empty actions, invalid action_id, rejection feedback buttons, action_id truncation. 237 tests pass.

### Change Log

- 2026-02-22: Implemented feedback (thumbs up/down, not relevant) on linking. All tasks complete, 233 tests pass.
- 2026-02-22: Code review fixes applied. 5 HIGH/MEDIUM issues resolved. 237 tests pass.

### Senior Developer Review (AI)

**Reviewer:** ai-experience on 2026-02-22

**Findings addressed:**
- **HIGH:** Feedback handler lacked try/except around audit_log → Added try/except with logger.exception per architecture.
- **HIGH:** Rejection notification missing explicit feedback test → Added test_feedback_buttons_added_for_suggested_alternatives.
- **MEDIUM:** No test for malformed action_id → Added test_invalid_action_id_returns_early_no_audit_log.
- **MEDIUM:** No test for empty actions → Added test_empty_actions_returns_early_no_audit_log.
- **MEDIUM:** action_id length not enforced → Added truncation in _build_action_id + test_action_id_truncated_when_key_exceeds_slack_limit.

**Outcome:** Approved. All HIGH and MEDIUM issues fixed.

### File List

- sidekick-slack-bot/config/logging.py (modified)
- sidekick-slack-bot/flows/blocks/feedback_buttons.py (new)
- sidekick-slack-bot/flows/blocks/ticket_confirmation.py (modified)
- sidekick-slack-bot/flows/blocks/approval_notification.py (modified)
- sidekick-slack-bot/flows/blocks/rejection_notification.py (modified)
- sidekick-slack-bot/flows/blocks/discovery_result.py (modified)
- sidekick-slack-bot/listeners/actions/feedback_actions.py (new)
- sidekick-slack-bot/listeners/actions/__init__.py (modified)
- sidekick-slack-bot/tests/flows/blocks/test_feedback_buttons.py (new)
- sidekick-slack-bot/tests/listeners/actions/test_feedback_actions.py (new)
- sidekick-slack-bot/tests/flows/blocks/test_ticket_confirmation.py (modified)
- sidekick-slack-bot/tests/flows/blocks/test_approval_notification.py (modified)
- sidekick-slack-bot/tests/flows/blocks/test_rejection_notification.py (modified)
- sidekick-slack-bot/tests/flows/blocks/test_discovery_result.py (modified)
- sidekick-slack-bot/tests/flows/test_discovery_flow.py (modified)
- sidekick-slack-bot/tests/config/test_logging.py (modified)
