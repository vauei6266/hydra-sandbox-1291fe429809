# Story 4.2: Approval Notification Message

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to receive a Slack message when my initiative is approved, with standards and next steps,
so that I can start implementation quickly (FR8, FR11).

## Acceptance Criteria

1. **Given** an initiative was approved (Story 4.1)
   **When** the bot sends the Slack message to the requester
   **Then** the message uses Block Kit with action-heavy layout

2. **And** it includes: approval confirmation, required standards (Green stack links), blueprint links if relevant, KB references

3. **And** it lists related initiatives to collaborate with; duplication risk is flagged where applicable (e.g., "AIPO-101 — potential overlap")

4. **And** actions include: "View standards", "Related initiatives", "Start implementation"

5. **And** the message is sent as DM or in the original request thread

## Tasks / Subtasks

- [x] Task 1: Approval Block Kit builder (AC: #1, #2, #3, #4)
  - [x] Create `flows/blocks/approval_notification.py` (or extend blocks module)
  - [x] Build structure: section (approval confirmation) → context (standards, blueprints, KB refs) → related initiatives (with overlap flag) → actions
  - [x] Use action-heavy layout per epics; follow ticket_confirmation pattern (blocks, fallback_text)
  - [x] Integrate config/green_stack.py for standards links (populate or stub)

- [x] Task 2: Wire approval message into status_notify (AC: #1, #5)
  - [x] In flows/status_notify.py: when new_status == "Approved", build approval blocks and post to user
  - [x] Use reporter_slack_id for DM (chat.postMessage channel=user_id) or thread_ts if available
  - [x] Fetch initiative details (summary, related initiatives, KB refs) from Jira/Confluence
  - [x] Handle reporter_slack_id None: log, optionally post to configured channel

- [x] Task 3: Green stack and related data (AC: #2, #3)
  - [x] Populate or wire config/green_stack.py with standards links (Green stack KB URLs)
  - [x] Fetch related initiatives from Jira (links/issuelinks); include duplication flag from labels
  - [x] Include blueprint links if AIPO stores them; KB references from ticket or config

- [x] Task 4: Tests (AC: all)
  - [x] Test approval_notification block builder: assert structure, actions, related initiatives
  - [x] Test status_notify with Approved status: mock Slack post, assert DM sent to reporter
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 4 objective:** Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps. Story 4.2 implements the **approval** message. Story 4.1 delivered event detection and handoff; status_notify receives enriched event (initiative_key, new_status, reporter_slack_id, approval_metadata). Story 4.2: add the actual approval Block Kit and Slack send.

**Story placement:** Second story in Epic 4. Depends on 4.1 (event detection, status_notify stub). Story 4.3: rejection message. Story 4.4: generic status update.

**FRs covered:** FR8 (approval: standards, blueprints, KB, related initiatives), FR11 (related initiatives, duplication risk).

**Critical constraint:** Only implement for **Approved** status. Rejection (4.3) and generic status (4.4) are separate stories. Do not change webhook filtering or event handoff logic from 4.1.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   ├── blocks/
│   │   ├── approval_notification.py   # NEW: Block Kit builder for approval message
│   │   └── __init__.py               # MODIFY: export build_approval_notification_blocks
│   ├── status_notify.py              # MODIFY: when Approved → build + post approval blocks
│   └── ...
├── config/
│   └── green_stack.py                # MODIFY: add standards links (or stub with placeholders)
├── tools/
│   └── jira/
│       └── client.py                 # MODIFY if needed: get related initiatives, blueprint links
└── tests/
    └── flows/
        ├── blocks/
        │   └── test_approval_notification.py  # NEW
        └── test_status_notify.py      # MODIFY: add Approved path tests
```

**Alignment with architecture.md:** "Block templates: approval_notification, rejection_notification" [Source: epics.md, Additional Requirements]. Architecture: `flows/status_notify.py` for Slack message formatting; `config/green_stack.py` for Green stack links. [Source: architecture.md#Requirements to Structure Mapping, #Technical Constraints].

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Block Kit layout** | Action-heavy per epics/PRD. Structure: section → context → divider → actions. Same pattern as ticket_confirmation, discovery_result. |
| **Content** | Approval confirmation text; Green stack links (from config); blueprint links if in Jira; KB references; related initiatives list. |
| **Related initiatives** | Fetch from Jira issue links (issuelinks). If labels indicate "potential overlap", flag in message. |
| **Actions** | "View standards" (link to Green stack), "Related initiatives" (link or expand), "Start implementation" (link to ticket or KB). |
| **Delivery** | DM to reporter (channel=reporter_slack_id) or thread where initiative was requested. If reporter_slack_id None: log, optionally fallback channel. |
| **Green stack** | Configurable in config/green_stack.py; not hardcoded. [Source: architecture.md#Technical Constraints]. |

### Architecture Compliance

- **status_notify flow:** Story 4.1 built the stub. 4.2 implements the Approved branch: call block builder, then chat.postMessage. [Source: architecture.md#Requirements to Structure Mapping]
- **Green stack configurable:** config/green_stack.py holds links; version without code changes. [Source: architecture.md#Technical Constraints]
- **Audit logging:** Continue using audit_log for slack_send with status, resource_id. [Source: architecture.md#Format Patterns]
- **Bot service account:** Jira/Confluence calls use existing bot credentials. [Source: architecture.md#Authentication & Security]

### Library/Framework Requirements

- **slack_sdk:** WebClient.chat_postMessage(blocks=..., channel=user_id, text=fallback). Same as ticket_confirmation, discovery_result.
- **Slack Block Kit:** SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement, PlainTextObject, MarkdownTextObject. Follow ticket_confirmation pattern.
- **Jira client:** May need get_related_initiatives(key) or extend get_issue to include issuelinks if not already present.

### File Structure Requirements

- **Create:** flows/blocks/approval_notification.py, tests/flows/blocks/test_approval_notification.py
- **Modify:** flows/status_notify.py (Approved branch), flows/blocks/__init__.py, config/green_stack.py
- **Do NOT create:** Rejection Block Kit (4.3), generic status block (4.4)
- **Do NOT modify:** webhook_handler.py, event parsing, filtering logic from 4.1

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test approval block builder:** Assert structure (section, context, actions), Green stack links present, related initiatives formatted, duplication flag.
- **Test status_notify Approved:** Mock JiraClient.get_issue, slack.chat_postMessage; assert approval blocks sent to reporter_slack_id.
- Ruff check and format.

### Previous Story Intelligence

**From Story 4.1 (Jira Status Change Detection):**
- status_notify.run_status_notify receives enriched event: initiative_key, new_status, reporter_slack_id, reporter_email, approval_metadata.
- _do_handoff currently logs only. Replace/extend for Approved: build approval blocks, post to reporter.
- JiraClient.get_issue returns issue_data with reporter, resolution, comment. approval_metadata extracted by _extract_approval_metadata.
- Retry logic (3 attempts, exponential backoff) already in place.
- Audit: slack_send with resource_id, status. Keep same pattern.

**From Story 3.4 (Ticket Confirmation Block):**
- Block pattern: build_*_blocks returns (blocks: list[dict], fallback_text: str). Use _blocks_to_dicts helper or equivalent.
- Structure: SectionBlock → ContextBlock → DividerBlock → ActionsBlock. Related initiatives in context with links.
- MAX_RELATED_DISPLAY = 5; truncate long text.
- flows/blocks/ has ticket_confirmation, discovery_result, dedup_warning. Add approval_notification.

**From Story 3.3 (NL Extraction, Jira create):**
- Related initiatives linked at creation. Jira issue may have issuelinks. Inspect issue.fields.issuelinks for related keys.
- Duplication labels applied when partial overlap. Check labels for "potential-duplicate" or similar.

### Latest Tech Information

**Slack Block Kit — action-heavy layout:**
- ActionsBlock supports up to 5 elements (buttons). Use LinkButtonElement for "View standards", "Related initiatives", "Start implementation".
- ContextBlock for metadata (short, gray text). SectionBlock for main content.
- Copy guidelines: short headings ≤60 chars, plain language, descriptive link text. [Source: epics.md]

**Slack API — chat.postMessage:**
- channel=user_id for DM (user_id from users_lookupByEmail).
- blocks=... for Block Kit. text=fallback for notifications.
- thread_ts: if initiative was requested in thread, use that for reply context.

**Jira REST — issue links:**
- GET issue?fields=issuelinks returns inward/outward links. Extract related initiative keys.
- Custom fields may hold blueprint URLs; inspect AIPO schema.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Block templates: approval_notification (this story), rejection_notification (4.3), generic status (4.4). [Source: epics.md, architecture.md]
- Green stack: configurable in config/green_stack.py. Currently stub (GREEN_STACK = {}). Populate with actual links or placeholders.

### References

- [Source: epics.md#Story 4.2 — Approval Notification Message]
- [Source: architecture.md#Requirements to Structure Mapping — Approval, Rejection & Status Flow]
- [Source: architecture.md#Technical Constraints — Green stack standards]
- [Source: flows/blocks/ticket_confirmation.py — Block Kit pattern, _blocks_to_dicts]
- [Source: flows/status_notify.py — run_status_notify, _do_handoff, enriched event]
- [Source: 4-1-jira-status-change-detection.md — event structure, retry, reporter lookup]

## Change Log

- 2026-02-19: Story 4.2 implementation complete — approval Block Kit, status_notify Approved branch, green_stack, Jira issuelinks, tests.
- 2026-02-19: Code review fixes — blueprint/KB extraction from ticket (ADF + custom fields), fallback channel, audit log for sent, thread_ts support, overlap docstring. Added tests.

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented approval Block Kit builder per ticket_confirmation pattern (section → context → related initiatives → divider → actions). Actions: View standards, Related initiatives, Start implementation.
- Extended JiraClient.get_issue with include_issuelinks parameter to fetch issuelinks, labels, summary for approval flow.
- Wired status_notify: when new_status == "Approved", build approval blocks and chat_postMessage to reporter_slack_id. Handles reporter_slack_id None with warning log.
- Populated config/green_stack.py with placeholder standards links. Related initiatives extracted from issuelinks; overlap flag from potential-duplicate/potential-overlap labels.
- Tests: 5 approval_notification block tests, 2 new status_notify Approved path tests. All 214 tests pass; ruff check and format pass.
- Code review fixes (2026-02-19): Blueprint/KB extraction from Jira description (ADF) and custom fields; APPROVAL_FALLBACK_CHANNEL for reporter_slack_id None; audit_log status=“sent” on successful Slack post; thread_ts/channel_id support for original-request-thread; overlap flag docstring; KB_REFERENCES config; 4 new tests.

### File List

- sidekick-slack-bot/config/settings.py (modified — APPROVAL_FALLBACK_CHANNEL)
- sidekick-slack-bot/.env.example (modified — fallback channel doc)
- sidekick-slack-bot/flows/blocks/approval_notification.py (new)
- sidekick-slack-bot/flows/blocks/__init__.py (modified)
- sidekick-slack-bot/flows/status_notify.py (modified)
- sidekick-slack-bot/config/green_stack.py (modified)
- sidekick-slack-bot/tools/jira/client.py (modified)
- sidekick-slack-bot/tests/flows/blocks/test_approval_notification.py (new)
- sidekick-slack-bot/tests/flows/test_status_notify.py (modified)
