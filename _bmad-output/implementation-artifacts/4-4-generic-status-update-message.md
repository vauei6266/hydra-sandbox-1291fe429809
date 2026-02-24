# Story 4.4: Generic Status Update Message

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to receive Slack notifications for other Jira status changes (e.g., In Progress, Backlog),
so that I stay informed (FR10).

## Acceptance Criteria

1. **Given** an AIPO initiative status changes to a non-approval/decline state
   **When** the bot sends the notification
   **Then** the message uses clear, human-readable explanations

2. **And** it includes a link to the Jira ticket

3. **And** it follows the same Block Kit structure and layout principles

## Tasks / Subtasks

- [x] Task 1: Generic status Block Kit builder (AC: #1, #2, #3)
  - [x] Create `flows/blocks/generic_status_notification.py`
  - [x] Build structure: section (status update text) → context (initiative key, optional summary) → divider → actions
  - [x] Use action-heavy layout per epics; follow approval_notification/rejection_notification pattern (blocks, fallback_text)
  - [x] Actions: "View ticket" (link to Jira browse URL)
  - [x] Human-readable status text: e.g., "AIPO-123 moved to In Progress", "AIPO-456 is now in Backlog"

- [x] Task 2: Extend webhook to pass generic status changes (AC: #1)
  - [x] In `tools/jira/webhook_handler.py`: extend ALLOWED_STATUSES to include generic statuses (In Progress, Backlog, Done, To Do, etc.)
  - [x] Option: Add GENERIC_STATUSES config or derive from "not Approved/Declined"
  - [x] Parse and pass through initiative_key, new_status to status_notify
  - [x] Do NOT change Approved/Declined filtering behavior

- [x] Task 3: Wire generic status message into status_notify (AC: #1, #2, #3)
  - [x] In flows/status_notify.py: add else branch in _do_handoff when new_status is NOT Approved or Declined
  - [x] Call build_generic_status_notification_blocks and post to reporter_slack_id (DM) or fallback channel
  - [x] For generic status: include_links=False (no issuelinks needed); still fetch reporter for DM targeting
  - [x] Handle reporter_slack_id None: log, optionally post to APPROVAL_FALLBACK_CHANNEL
  - [x] Support thread_ts/channel_id for original-request-thread delivery when available

- [x] Task 4: Tests (AC: all)
  - [x] Test generic_status_notification block builder: assert structure, human-readable text, View ticket action
  - [x] Test webhook with In Progress, Backlog: assert event passed to status_notify
  - [x] Test status_notify with generic status: mock Slack post, assert DM sent to reporter
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 4 objective:** Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps. Story 4.4 implements the **generic status update** message for all statuses other than Approved and Declined. Stories 4.1–4.3 delivered: event detection, approval Block Kit, rejection Block Kit. Story 4.4: extend webhook to accept generic statuses and send simpler notifications (In Progress, Backlog, Done, To Do, etc.).

**Story placement:** Fourth story in Epic 4. Depends on 4.1 (event detection, status_notify flow), 4.2 (approval pattern), 4.3 (rejection pattern). This is the final story in Epic 4.

**FRs covered:** FR10 (Jira status changes reflected in Slack with clear, human-readable explanations).

**Critical constraint:** Generic status message is **simpler** than approval/rejection. No Green stack, no alternatives, no approval metadata. Just: status change text + Jira link + Block Kit structure. Do not change approval (4.2) or rejection (4.3) logic.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   ├── blocks/
│   │   ├── generic_status_notification.py   # NEW: Block Kit builder for generic status
│   │   └── __init__.py                      # MODIFY: export build_generic_status_notification_blocks
│   ├── status_notify.py                     # MODIFY: add else branch for generic status
│   └── ...
├── tools/
│   └── jira/
│       └── webhook_handler.py               # MODIFY: extend ALLOWED_STATUSES for generic statuses
└── tests/
    ├── flows/
    │   ├── blocks/
    │   │   └── test_generic_status_notification.py  # NEW
    │   └── test_status_notify.py             # MODIFY: add generic status path tests
    └── tools/
        └── jira/
            └── test_webhook_handler.py       # MODIFY: add generic status parsing tests
```

**Alignment with architecture.md:** "Block templates: approval_notification, rejection_notification, generic_status" [Source: epics.md, Additional Requirements]. Architecture: `flows/status_notify.py` for Slack message formatting. Webhook currently filters Approved/Declined only; Story 4.4 extends to generic statuses. [Source: architecture.md#Requirements to Structure Mapping].

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Block Kit layout** | Same structure as approval/rejection: section → context → divider → actions. Simpler content. |
| **Content** | Human-readable status text: e.g., "AIPO-123 moved to In Progress", "AIPO-456 is now in Backlog". Use new_status value from Jira. |
| **Jira link** | initiative_url = f"{JIRA_BASE_URL}/browse/{initiative_key}". Include in context and as "View ticket" action. |
| **Actions** | Single action: "View ticket" (LinkButtonElement to Jira browse URL). Max 5 elements per ActionsBlock. |
| **Delivery** | DM to reporter (channel=reporter_slack_id) or thread. If reporter_slack_id None: log, optionally fallback channel. Same as 4.2, 4.3. |
| **Status values** | Jira workflow statuses vary (In Progress, Backlog, Done, To Do, etc.). Use toString from changelog. Do not hardcode list; accept any status that is not Approved/Declined. |
| **Include links** | Generic status does NOT need issuelinks. run_status_notify: include_links = new_status in ("Approved", "Declined"). For generic: include_links=False (already correct). |

### Architecture Compliance

- **status_notify flow:** Extend _do_handoff: add else branch when new_status not in (Approved, Declined). Call generic status block builder, then chat.postMessage. [Source: architecture.md#Requirements to Structure Mapping]
- **Webhook:** Extend parse_jira_webhook to pass through statuses beyond Approved/Declined. Current ALLOWED_STATUSES = {"Approved", "Declined"}. Add generic statuses or use inverse filter. [Source: webhook_handler.py#ALLOWED_STATUSES]
- **Audit logging:** Continue using audit_log for slack_send with status, resource_id. [Source: architecture.md#Format Patterns]
- **Bot service account:** Jira get_issue uses existing bot credentials. [Source: architecture.md#Authentication & Security]

### Library/Framework Requirements

- **slack_sdk:** WebClient.chat_postMessage(blocks=..., channel=user_id, text=fallback). Same as approval_notification, rejection_notification.
- **Slack Block Kit:** SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement, MarkdownTextObject. Follow approval_notification pattern.
- **Jira client:** get_issue(key) for reporter lookup. include_issuelinks=False for generic (no need for related initiatives).

### File Structure Requirements

- **Create:** flows/blocks/generic_status_notification.py, tests/flows/blocks/test_generic_status_notification.py
- **Modify:** flows/status_notify.py (add generic branch), flows/blocks/__init__.py, tools/jira/webhook_handler.py (extend status filter)
- **Do NOT modify:** approval_notification, rejection_notification; webhook_handler event parsing (only ALLOWED_STATUSES); event handoff structure from 4.1

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test generic status block builder:** Assert structure (section, context, divider, actions), human-readable text present, "View ticket" action links to initiative_url.
- **Test webhook generic status:** Mock POST with In Progress or Backlog; assert event returned and status_notify invoked.
- **Test status_notify generic:** Mock JiraClient.get_issue, slack.chat_postMessage; assert generic blocks sent to reporter_slack_id.
- Ruff check and format.

### Previous Story Intelligence

**From Story 4.3 (Rejection Notification Message):**
- build_rejection_notification_blocks returns (blocks: list[dict], fallback_text: str). Use _blocks_to_dicts helper. generic_status must follow same pattern.
- status_notify._do_handoff: Declined branch fetches issue with include_issuelinks=True. For generic: include_links=False (run_status_notify already sets this based on new_status).
- Delivery pattern: channel_id = reporter_slack_id or APPROVAL_FALLBACK_CHANNEL; thread_ts + channel_for_thread for original-request-thread.
- Audit: slack_send with status="sent" on successful post.

**From Story 4.2 (Approval Notification Message):**
- build_approval_notification_blocks structure: section → context → related initiatives → divider → actions. Generic is simpler: section → context (key + optional summary) → divider → actions.
- initiative_url = f"{JIRA_BASE_URL}/browse/{initiative_key}"

**From Story 4.1 (Jira Status Change Detection):**
- webhook_handler.ALLOWED_STATUSES = frozenset({"Approved", "Declined"}). Comment says "Story 4.4 will handle generic status". Extend to include In Progress, Backlog, Done, To Do, etc. Or: ALLOWED_STATUSES = all known AIPO workflow statuses; status_notify routes by new_status.
- parse_jira_webhook returns {initiative_key, new_status, project_key}. Same structure for generic.
- run_status_notify receives event; enriches with reporter, Slack ID. For generic: same enrichment, no approval_metadata needed.

**Webhook status filter strategy:** Two approaches: (1) Extend ALLOWED_STATUSES to explicit list (In Progress, Backlog, Done, To Do, ...). (2) Inverse: pass through any status change for AIPO Initiative except filter nothing—let status_notify route. Recommended: (1) Explicit list for clarity and to avoid noise (e.g., "Resolved" if different from Done). Check AIPO workflow for exact status names.

### Latest Tech Information

**Slack Block Kit — generic status:**
- Simpler than approval/rejection. SectionBlock for main text. ContextBlock for metadata. ActionsBlock with single LinkButtonElement.
- Copy guidelines: short headings ≤60 chars, plain language. [Source: epics.md]
- Human-readable: "AIPO-123 moved to In Progress" or "AIPO-123 is now In Progress". Avoid jargon.

**Jira workflow statuses:**
- AIPO project workflow statuses may include: To Do, Backlog, In Progress, In Review, Done, Approved, Declined. Verify in Jira project settings.
- changelog item toString gives the display name. Use as-is for user-facing text.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Block templates: approval_notification (4.2), rejection_notification (4.3), generic_status (this story). [Source: epics.md, architecture.md]
- UX: "Jira status changes reflected in Slack with clear, human-readable explanations." FR10. [Source: epics.md]

### References

- [Source: epics.md#Story 4.4 — Generic Status Update Message]
- [Source: architecture.md#Requirements to Structure Mapping — Approval, Rejection & Status Flow]
- [Source: flows/blocks/approval_notification.py — Block Kit pattern, _blocks_to_dicts]
- [Source: flows/blocks/rejection_notification.py — Block Kit pattern, fallback_text]
- [Source: flows/status_notify.py — run_status_notify, _do_handoff, enrichment]
- [Source: tools/jira/webhook_handler.py — ALLOWED_STATUSES, parse_jira_webhook]
- [Source: 4-3-rejection-notification-message.md — rejection flow, delivery pattern]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Task 1: Created `flows/blocks/generic_status_notification.py` with Block Kit builder (section → context → divider → actions). Returns (blocks, fallback_text) per approval/rejection pattern.
- Task 2: Webhook now accepts any status from changelog (no hardcoded list per spec). status_notify routes Approved/Declined vs generic.
- Task 3: Added else branch in status_notify._do_handoff for generic status. Calls build_generic_status_notification_blocks, posts to reporter_slack_id or fallback channel. JiraClient now always fetches summary for DM context. Passed issue_data for generic (needed for summary).
- Task 4: Added tests in test_generic_status_notification.py, test_webhook_handler.py, test_status_notify.py. All 236 tests pass. Ruff check and format applied.
- Code review (2026-02-19): Fixed webhook to accept any status (removed hardcoded ALLOWED_STATUSES); generic_status_notification now uses shared blocks_to_dicts; added tests for generic fallback/no-reporter, empty initiative_url, any-status webhook; updated docstrings.

### Change Log

- 2026-02-19: Implemented generic status notification for Jira status changes. Added Block Kit builder, webhook accepts any status (no hardcoded list), wired status_notify else branch. All ACs satisfied.
- 2026-02-19: Code review fixes: webhook accepts any status per spec; use shared blocks_to_dicts; added 4 tests (generic fallback, empty URL, any-status); updated docstrings.

### File List

- sidekick-slack-bot/flows/blocks/generic_status_notification.py (NEW)
- sidekick-slack-bot/flows/blocks/__init__.py (MODIFY)
- sidekick-slack-bot/flows/status_notify.py (MODIFY)
- sidekick-slack-bot/tools/jira/webhook_handler.py (MODIFY)
- sidekick-slack-bot/tools/jira/client.py (MODIFY)
- sidekick-slack-bot/tests/flows/blocks/test_generic_status_notification.py (NEW)
- sidekick-slack-bot/tests/flows/test_status_notify.py (MODIFY)
- sidekick-slack-bot/tests/tools/jira/test_webhook_handler.py (MODIFY)
