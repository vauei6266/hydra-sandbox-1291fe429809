# Story 5.1: Reporter Field on Ticket

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want the Reporter (user who created the ticket) to be set when creating a Jira Initiative,
so that ticket attribution is correct and the requester can be notified on status changes (FR5).

## Acceptance Criteria

1. **Given** the ticket creation flow exists (Story 3.3)
   **When** the bot creates a Jira Initiative ticket
   **Then** the Reporter field is set to the Slack user who submitted the request

2. **And** Slack user ID is mapped to Jira user (via Jira user lookup, email, or account ID) where possible

3. **And** if mapping fails, the ticket is still created and the failure is logged

4. **And** the requester can be identified for status notifications (Story 4.1)

## Tasks / Subtasks

- [x] Task 1: Slack user → Jira reporter mapping (AC: #1, #2)
  - [x] Add helper: Slack user_id → email (users.info) → Jira user search by email → accountId
  - [x] Reuse pattern from status_notify._lookup_slack_user_by_email (Jira→Slack); implement reverse (Slack→Jira)
  - [x] Use atlassian Jira: jira.user_find_by_user_string(query=email) for Jira Cloud
  - [x] Return Jira accountId for reporter field

- [x] Task 2: Extend create_issue to accept and set reporter (AC: #1, #3)
  - [x] Add reporter_account_id (or reporter) parameter to JiraClient.create_issue
  - [x] Include reporter in fields payload: `{"reporter": {"accountId": "..."}}` per Jira Cloud REST v3
  - [x] If reporter_account_id is None, omit reporter (ticket still created; default reporter may apply)
  - [x] Log mapping failure; do NOT fail ticket creation

- [x] Task 3: Wire reporter into ticket_creation flow (AC: #1, #2, #3, #4)
  - [x] In flows/ticket_creation.run_ticket_creation: before jira.create_issue, resolve reporter from user_id
  - [x] Pass Slack WebClient (or inject lookup) to resolve email from user_id; then Jira user search
  - [x] Pass reporter_account_id to jira.create_issue
  - [x] Ensure status_notify (Story 4.1) can use reporter for DM targeting—already works if reporter set on ticket

- [x] Task 4: Tests (AC: all)
  - [x] Test reporter mapping: mock Slack users.info, Jira user search; assert accountId returned
  - [x] Test mapping failure: assert ticket still created, failure logged
  - [x] Test create_issue with reporter: assert fields include reporter.accountId
  - [x] Test create_issue without reporter: assert ticket created, no reporter in payload
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.1 adds the **Reporter field** to Jira ticket creation. PRD §7.2 requires Reporter (user who created the ticket). Story 4.1 (status notifications) already uses reporter from Jira issue to target Slack DM—setting reporter at create ensures the requester receives approval/rejection/generic status notifications.

**Story placement:** First story in Epic 5. Depends on Story 3.3 (ticket creation), Story 4.1 (status change detection, reporter enrichment). No previous story in Epic 5.

**FRs covered:** FR5 (Reporter field on Jira ticket creation).

**Critical constraint:** If Slack→Jira mapping fails, **ticket creation must NOT fail**. Log the failure and create ticket without reporter. Status notifications will fall back to APPROVAL_FALLBACK_CHANNEL when reporter_slack_id is missing (already implemented in status_notify).

### Implementation Approach (CRITICAL)

**JiraClient uses atlassian-python-api** — not raw requests. Stories 2.2 and 3.3 originally specified requests; the project has adopted atlassian-python-api (v4.0.7 in .venv). JiraClient MUST wrap `atlassian.jira.Jira` for search, create_issue, get_issue, link_issues, and user lookup. This provides better auth handling, retries, and REST v3 compatibility.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   └── ticket_creation.py           # MODIFY: resolve reporter, pass to create_issue
├── tools/
│   └── jira/
│       └── client.py                # MODIFY: create_issue accepts reporter_account_id, sets reporter in fields
├── config/ or flows/
│   └── (user_lookup helper)         # NEW or in flows: Slack user_id → email → Jira accountId
└── tests/
    ├── flows/
    │   └── test_ticket_creation.py  # MODIFY: add reporter path tests
    └── tools/
        └── jira/
            └── test_*_client*.py    # MODIFY: test create_issue with reporter
```

**Alignment with architecture.md:** tools/jira/client.py for Jira REST; flows/ticket_creation for orchestration. [Source: architecture.md#Requirements to Structure Mapping]. status_notify already enriches with reporter from Jira issue; setting reporter at create ensures requester gets DMs.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Jira implementation** | **Use atlassian-python-api** (Jira class). JiraClient wraps `atlassian.jira.Jira`. Do NOT use raw requests. |
| **Jira Reporter field** | Jira Cloud REST v3: `fields.reporter` = `{"accountId": "<jira-account-id>"}`. Do not use username; use accountId. |
| **Slack → Jira mapping** | 1) Slack users.info(user_id) → email. 2) Jira via atlassian: `jira.user_find_by_user_string(query=email)`. 3) Extract accountId from first match. |
| **Fallback on failure** | If users.info fails, email missing, or Jira user not found: log warning, create ticket without reporter. Do NOT raise. |
| **WebClient dependency** | ticket_creation receives client (WebClient) from listener. Use client.users_info(user=user_id) for Slack profile. |
| **Jira user search** | Use atlassian Jira: `jira.user_find_by_user_string(query=email)` (Jira Cloud) — searches displayName and emailAddress. Returns list; first result's `accountId`. Or `get_all_assignable_users_for_project(project_key)` if project-scoped; filter by email client-side. |

### Architecture Compliance

- **Bot service account:** Jira API calls use bot credentials. Reporter is a different user (Slack requester); Jira allows setting reporter if project permissions allow. [Source: architecture.md#Authentication & Security]
- **Audit logging:** Log reporter mapping success/failure in audit_log (action: ticket_create, status, message). [Source: architecture.md#Format Patterns]
- **Error handling:** Try/except at boundaries; log; never leave user without response. Ticket creation proceeds even if reporter fails. [Source: architecture.md#Process Patterns]

### Library/Framework Requirements

- **atlassian-python-api (REQUIRED):** JiraClient MUST use `atlassian.jira.Jira`. `jira.create_issue(fields=dict)` accepts fields; add `reporter: {"accountId": "..."}` to fields. User search: `jira.user_find_by_user_string(query=email)` (Jira Cloud). Add to requirements.txt if missing.
- **slack_sdk WebClient:** users_info(user=user_id) returns user profile. Extract profile.email or similar. Check Slack API for exact field (may be in user.profile.email).
- **Jira REST API v3:** Via atlassian-python-api. POST /rest/api/3/issue with fields.reporter = {accountId}. User lookup via atlassian Jira methods.

### File Structure Requirements

- **Modify:** flows/ticket_creation.py (resolve reporter, pass to create_issue), tools/jira/client.py (create_issue reporter param)
- **Create (if needed):** Helper module for Slack→Jira user mapping (e.g., tools/user_mapping.py or in flows)
- **Do NOT modify:** status_notify (already handles missing reporter_slack_id); new_initiative flow entry; extraction; dedup

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test reporter mapping:** Mock Slack users_info, Jira user search; assert accountId returned. Test email-not-found, Jira-user-not-found.
- **Test create_issue with reporter:** Assert fields include reporter.accountId when passed.
- **Test create_issue without reporter:** Assert ticket created, no reporter in payload (or omit).
- **Test ticket_creation flow:** Mock mapping to return accountId; assert create_issue called with reporter_account_id.
- **Test mapping failure in flow:** Mock mapping to return None; assert ticket still created, audit log contains failure.
- Ruff check and format.

### Previous Story Intelligence

**From Story 4.4 (Generic Status Update Message):**
- status_notify enriches event with reporter from Jira issue: reporter dict has emailAddress. Uses _lookup_slack_user_by_email(slack, email) for Jira→Slack. We need reverse: Slack user_id → email → Jira accountId.
- Delivery: channel_id = reporter_slack_id or APPROVAL_FALLBACK_CHANNEL. If reporter not set on ticket, Jira issue has no reporter or default; status_notify may get reporter_email=None, reporter_slack_id=None → fallback channel.

**From Story 4.1–4.3:**
- Webhook passes initiative_key, new_status. status_notify fetches issue via jira.get_issue, extracts reporter. Setting reporter at create ensures get_issue returns correct reporter for DM targeting.

**From Story 3.3 (NL Extraction and Jira Ticket Creation):**
- ticket_creation.run_ticket_creation receives user_id (Slack), calls jira.create_issue(actor_id=user_id). create_issue currently does not set reporter. Add reporter resolution before create, pass reporter_account_id.

### Latest Tech Information

**atlassian-python-api (v4.x) — Jira integration:**
- `from atlassian import Jira` — instantiate with url, username (email), token.
- `jira.create_issue(fields={...})` — fields dict; add `"reporter": {"accountId": "..."}` for reporter.
- `jira.user_find_by_user_string(query=email)` — Jira Cloud: searches displayName and emailAddress; returns list of users. Extract accountId from first match.
- `jira.get_all_assignable_users_for_project(project_key)` — project-scoped; filter by email client-side if needed.
- Handles auth, retries, and REST v3 compatibility.

**Jira Cloud REST API v3 — Create Issue (via atlassian):**
- POST /rest/api/3/issue
- fields.reporter: `{"accountId": "string"}` — Jira Cloud uses accountId, not username.
- Reporter must be a user with access to the project. Bot service account creates on behalf of user; setting reporter to requester is allowed if they have project access.

**Slack API — users.info:**
- users.info(token, user=user_id) returns user object. user.profile.email may be restricted by workspace settings. If email not in profile, consider users.lookupByEmail (requires email) or workspace-specific mapping.

**Jira user search (atlassian):**
- `jira.user_find_by_user_string(query=email)` — Jira Cloud: searches displayName and emailAddress. Returns list; use first result's accountId.
- `jira.get_all_assignable_users_for_project(project_key)` — project-scoped; filter by email if needed.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Reporter field: PRD §7.2 "Reporter - the user who created the ticket". [Source: ai-internal-enablement-slack-bot-prd.md]
- status_notify uses reporter for DM targeting. [Source: flows/status_notify.py]

### References

- [Source: epics.md#Story 5.1 — Reporter Field on Ticket]
- [Source: architecture.md#Authentication & Security — Bot service account]
- [Source: flows/status_notify.py — _lookup_slack_user_by_email, reporter enrichment]
- [Source: flows/ticket_creation.py — run_ticket_creation, jira.create_issue]
- [Source: PRD §7.2 — Reporter field requirement]
- [Source: Jira REST API v3 — Create issue, reporter field]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented `tools/user_mapping.py`: `resolve_slack_user_to_jira_account_id(slack_client, user_id, jira_client)` — Slack users.info → email → Jira user_find_by_user_string → accountId. Returns None on failure; logs and audit_log; no exceptions.
- Extended `tools/jira/client.py`: `create_issue(..., reporter_account_id=None)` — adds `reporter: {"accountId": "..."}` to fields when provided. Omits reporter when None.
- Wired reporter in `flows/ticket_creation.py`: before `create_issue`, resolves reporter via `resolve_slack_user_to_jira_account_id`; passes `reporter_account_id` into `jira.create_issue`. On mapping failure, still creates ticket without reporter (AC#3).
- Added tests: `tests/tools/test_user_mapping.py`, `tests/tools/test_jira_client.py`, `tests/flows/test_ticket_creation.py` (reporter success/failure paths).
- Ruff check and format applied.

### Senior Developer Review (AI)

- **2026-02-22**: Code review found 9 issues. Fixed: (1) app_mention_callback was empty—implemented discovery trigger; (2) user_mapping now audit_logs when Jira returns user with no accountId; (3) added audit_log assertions to tests; (4) removed redundant `if client` in ticket_creation; (5) added tests for Jira error string, no accountId, audit_log on failure, reporter resolution raises; (6) added DEDUP_MIN_QUERY_LENGTH to config (pre-existing); (7) ruff format verified. Story 5.1 tests: 21 passed.

### File List

- sidekick-slack-bot/tools/user_mapping.py (NEW)
- sidekick-slack-bot/tools/jira/client.py (MODIFIED)
- sidekick-slack-bot/flows/ticket_creation.py (MODIFIED)
- sidekick-slack-bot/tests/tools/test_user_mapping.py (NEW)
- sidekick-slack-bot/tests/tools/test_jira_client.py (MODIFIED)
- sidekick-slack-bot/tests/flows/test_ticket_creation.py (MODIFIED)
- sidekick-slack-bot/listeners/events/app_mention.py (MODIFIED — code review fix)
- sidekick-slack-bot/config/settings.py (MODIFIED — DEDUP_MIN_QUERY_LENGTH added)

## Change Log

- 2026-02-22: Story 5.1 implementation complete. Reporter field on Jira ticket creation; Slack→Jira user mapping; atlassian-python-api integration; tests.
- 2026-02-22: Code review fixes applied. 9 issues addressed; story status → done.
