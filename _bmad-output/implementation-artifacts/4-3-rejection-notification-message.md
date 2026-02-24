# Story 4.3: Rejection Notification Message

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to receive a Slack message when my initiative is declined, with reason and alternatives,
so that I know what to do next (FR9).

## Acceptance Criteria

1. **Given** an initiative was declined (Story 4.1)
   **When** the bot sends the Slack message to the requester
   **Then** the message includes: reason for rejection, suggested alternatives (reuse existing tools)

2. **And** it includes links to relevant initiatives or docs

3. **And** it uses Block Kit with action-heavy layout

4. **And** actions include: "View alternatives", "Suggested docs"

5. **And** the tone is helpful and non-bureaucratic per UX principles

## Tasks / Subtasks

- [x] Task 1: Rejection Block Kit builder (AC: #1, #2, #3, #4)
  - [x] Create `flows/blocks/rejection_notification.py`
  - [x] Build structure: section (rejection reason) → context (alternatives, links) → divider → actions
  - [x] Use action-heavy layout per epics; follow approval_notification pattern (blocks, fallback_text)
  - [x] Actions: "View alternatives", "Suggested docs"

- [x] Task 2: Wire rejection message into status_notify (AC: #1, #5)
  - [x] In flows/status_notify.py: when new_status == "Declined", build rejection blocks and post to user
  - [x] Use reporter_slack_id for DM (chat.postMessage channel=user_id) or thread_ts if available
  - [x] Fetch initiative details (summary, resolution, comment, related initiatives) from Jira
  - [x] Handle reporter_slack_id None: log, optionally post to configured channel

- [x] Task 3: Rejection metadata and alternatives (AC: #1, #2)
  - [x] Use _extract_approval_metadata for resolution + last_comment (rejection reason)
  - [x] Fetch related initiatives from Jira (issuelinks) as suggested alternatives
  - [x] Include KB/doc links if available from ticket or config; frame as "suggested docs"

- [x] Task 4: Tests (AC: all)
  - [x] Test rejection_notification block builder: assert structure, reason, alternatives, actions
  - [x] Test status_notify with Declined status: mock Slack post, assert DM sent to reporter
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 4 objective:** Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps. Story 4.3 implements the **rejection** message. Story 4.1 delivered event detection and handoff; Story 4.2 delivered approval message. Story 4.3: add rejection Block Kit when new_status == "Declined".

**Story placement:** Third story in Epic 4. Depends on 4.1 (event detection) and 4.2 (approval pattern). Story 4.4: generic status update message.

**FRs covered:** FR9 (rejection: reason, alternatives, links to initiatives/docs).

**Critical constraint:** Only implement for **Declined** status. Generic status (4.4) is separate. Do not change webhook filtering or event handoff logic from 4.1. Do not modify approval flow from 4.2.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   ├── blocks/
│   │   ├── rejection_notification.py   # NEW: Block Kit builder for rejection message
│   │   └── __init__.py                # MODIFY: export build_rejection_notification_blocks
│   ├── status_notify.py               # MODIFY: when Declined → build + post rejection blocks
│   └── ...
├── tools/
│   └── jira/
│       └── client.py                  # No change if get_issue(include_issuelinks=True) sufficient
└── tests/
    └── flows/
        ├── blocks/
        │   └── test_rejection_notification.py  # NEW
        └── test_status_notify.py      # MODIFY: add Declined path tests
```

**Alignment with architecture.md:** "Block templates: approval_notification, rejection_notification" [Source: epics.md, Additional Requirements]. Architecture: `flows/status_notify.py` for Slack message formatting. [Source: architecture.md#Requirements to Structure Mapping].

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Block Kit layout** | Action-heavy per epics/PRD. Structure: section (rejection reason) → context (alternatives, links) → divider → actions. Mirror approval_notification pattern. |
| **Content** | Rejection reason (from resolution + last_comment); suggested alternatives (related initiatives from issuelinks); links to relevant docs. |
| **Rejection reason** | Extract from Jira: resolution (e.g. "Declined"), last_comment (reviewer's explanation). Use _extract_approval_metadata—it already returns resolution and last_comment. |
| **Alternatives** | Related initiatives from issuelinks (same as approval); frame as "Suggested alternatives: AIPO-101, AIPO-102" with links. |
| **Actions** | "View alternatives" (link to first related initiative or Jira search), "Suggested docs" (KB link if available). Max 5 elements per ActionsBlock. |
| **Delivery** | DM to reporter (channel=reporter_slack_id) or thread. If reporter_slack_id None: log, optionally fallback channel. Same as 4.2. |
| **Tone** | Helpful, enabling, non-bureaucratic. Copy guidelines: short headings ≤60 chars, plain language. [Source: epics.md, ux-design-specification.md] |

### Architecture Compliance

- **status_notify flow:** Extend _do_handoff: add branch for new_status == "Declined". Call rejection block builder, then chat.postMessage. Mirror Approved branch structure. [Source: architecture.md#Requirements to Structure Mapping]
- **Audit logging:** Continue using audit_log for slack_send with status, resource_id. [Source: architecture.md#Format Patterns]
- **Bot service account:** Jira calls use existing bot credentials. [Source: architecture.md#Authentication & Security]
- **Green stack:** Rejection does NOT use green_stack.py; approval only. Rejection uses related initiatives + KB/docs. [Source: architecture.md#Technical Constraints]

### Library/Framework Requirements

- **slack_sdk:** WebClient.chat_postMessage(blocks=..., channel=user_id, text=fallback). Same as approval_notification, ticket_confirmation.
- **Slack Block Kit:** SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement, PlainTextObject, MarkdownTextObject. Follow approval_notification pattern.
- **Jira client:** get_issue(key, include_issuelinks=True) already returns issuelinks, labels, summary. Use for alternatives. resolution + comment from _extract_approval_metadata.

### File Structure Requirements

- **Create:** flows/blocks/rejection_notification.py, tests/flows/blocks/test_rejection_notification.py
- **Modify:** flows/status_notify.py (Declined branch), flows/blocks/__init__.py
- **Do NOT create:** Generic status block (4.4)
- **Do NOT modify:** webhook_handler.py, event parsing, filtering logic from 4.1; approval flow from 4.2

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test rejection block builder:** Assert structure (section, context, actions), reason present, alternatives formatted, actions "View alternatives" and "Suggested docs".
- **Test status_notify Declined:** Mock JiraClient.get_issue, slack.chat_postMessage; assert rejection blocks sent to reporter_slack_id.
- Ruff check and format.

### Previous Story Intelligence

**From Story 4.2 (Approval Notification Message):**
- build_approval_notification_blocks returns (blocks: list[dict], fallback_text: str). Use _blocks_to_dicts helper. rejection_notification must follow same pattern.
- status_notify._do_handoff: when new_status == "Approved", fetches issue with include_issuelinks=True, calls _extract_related_initiatives, builds approval blocks, posts to reporter_slack_id.
- _extract_approval_metadata returns resolution, last_comment. For Declined: resolution = "Declined" (or equivalent), last_comment = reviewer's reason. Reuse for rejection reason.
- include_links = new_status == "Approved" currently. Must extend to include_links = new_status in ("Approved", "Declined") so we fetch issuelinks for alternatives.

**From Story 4.1 (Jira Status Change Detection):**
- run_status_notify receives event: initiative_key, new_status. Enriches with reporter_slack_id via users_lookupByEmail.
- Retry logic (3 attempts, exponential backoff) already in place. No change needed.

**From Story 3.4 (Ticket Confirmation Block):**
- Block pattern: build_*_blocks returns (blocks, fallback_text). Structure: SectionBlock → ContextBlock → DividerBlock → ActionsBlock.
- MAX_RELATED_DISPLAY = 5; truncate long text. MAX_SUMMARY_DISPLAY_LEN = 500.

### Latest Tech Information

**Slack Block Kit — action-heavy layout:**
- ActionsBlock supports up to 5 elements. Use LinkButtonElement for "View alternatives", "Suggested docs".
- ContextBlock for metadata. SectionBlock for main content (rejection reason).
- Copy guidelines: short headings ≤60 chars, plain language. [Source: epics.md]

**Jira — Declined status:**
- AIPO workflow likely uses "Declined" or "Won't Do" for rejected initiatives. Verify exact status value in Jira project workflow.
- resolution field populated when status transitions to Declined.
- comment.comments[-1] often contains reviewer's explanation. _extract_approval_metadata already extracts last_comment.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD, ux-design-specification.md.
- Block templates: approval_notification (4.2), rejection_notification (this story), generic status (4.4). [Source: epics.md, architecture.md]
- UX: "If rejection: 'I know what to do' — explanation and alternatives." Tone: helpful, enabling, not bureaucratic. [Source: ux-design-specification.md]

### References

- [Source: epics.md#Story 4.3 — Rejection Notification Message]
- [Source: architecture.md#Requirements to Structure Mapping — Approval, Rejection & Status Flow]
- [Source: flows/blocks/approval_notification.py — Block Kit pattern; flows/blocks/utils.py — blocks_to_dicts]
- [Source: flows/status_notify.py — run_status_notify, _do_handoff, _extract_approval_metadata, _extract_related_initiatives]
- [Source: 4-2-approval-notification-message.md — approval flow, block structure, issuelinks]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented rejection Block Kit builder per approval_notification pattern; structure: section → context → divider → actions.
- Extended status_notify: include_links for Declined, Declined branch in _do_handoff using build_rejection_notification_blocks, _extract_approval_metadata, _extract_related_initiatives, _extract_blueprint_and_kb_from_issue.
- Added tests for rejection block structure and status_notify Declined path (DM to reporter, fallback channel).
- All 225 tests pass; ruff check and format pass.

### Senior Developer Review (AI)

**Reviewer:** ai-experience  
**Date:** 2026-02-19  
**Findings:** 6 (1 HIGH, 4 MEDIUM, 2 LOW). All HIGH and MEDIUM issues fixed.

**Fixes applied:**
- Added `test_declined_no_reporter_slack_id_logs_warning` to mirror Approved path (HIGH).
- Extracted shared `blocks_to_dicts` to `flows/blocks/utils.py`; updated approval_notification and rejection_notification (MEDIUM).
- Strengthened `test_structure_has_section_context_actions` with block order assertion (MEDIUM).
- Strengthened `test_declined_sends_dm_to_reporter` to verify rejection-specific block content (MEDIUM).

**Outcome:** Changes Requested → Fixed → Done.

### File List

- flows/blocks/rejection_notification.py (new)
- flows/blocks/utils.py (new)
- flows/blocks/approval_notification.py (modified — uses shared blocks_to_dicts)
- flows/blocks/__init__.py (modified)
- flows/status_notify.py (modified)
- tests/flows/blocks/test_rejection_notification.py (new)
- tests/flows/test_status_notify.py (modified)

### Change Log

- Story 4.3 implementation: rejection notification message for Declined initiatives (2026-02-19)
- Code review fixes: Declined no-fallback test, shared blocks_to_dicts, stronger block assertions (2026-02-19)
