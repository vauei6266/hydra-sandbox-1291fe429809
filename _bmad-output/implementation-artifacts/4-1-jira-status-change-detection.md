# Story 4.1: Jira Status Change Detection

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want the bot to detect when an AIPO initiative's status changes (approved/declined),
so that we can trigger Slack notifications (FR8, FR9, FR10).

## Acceptance Criteria

1. **Given** the bot is deployed and connected to Jira
   **When** an AIPO initiative status changes to Approved or Declined
   **Then** the bot receives the event (via webhook or polling as implemented)

2. **And** the requester (reporter) is identified for targeting the Slack message

3. **And** the event includes: initiative key, new status, approval/rejection metadata (reason, standards, etc.)

4. **And** failed deliveries are retried (queue recommended per architecture)

## Tasks / Subtasks

- [x] Task 1: Webhook receiver endpoint (AC: #1)
  - [x] Add HTTP endpoint to receive Jira webhooks (POST). Architecture: `tools/jira/webhook_handler.py` or equivalent.
  - [x] Validate incoming payload is from Jira (signature/secret if available; project filter for AIPO).
  - [x] Parse webhook payload for: issue key, status change (from changelog), project key.
  - [x] Filter: only process AIPO project, Initiative issuetype, status transitions to Approved or Declined.
  - [x] For local/Socket Mode: document ngrok or similar for public URL; or implement polling as fallback.

- [x] Task 2: Fetch issue details and identify requester (AC: #2, #3)
  - [x] Add `get_issue(key)` or equivalent to `JiraClient` to fetch full issue (reporter, status, custom fields).
  - [x] Extract reporter (requester) from issue: `fields.reporter` (accountId, emailAddress, displayName).
  - [x] Map reporter to Slack user: use `users.lookupByEmail` with reporter email, or stored mapping from ticket creation.
  - [x] Extract approval/rejection metadata: resolution, comment, or custom fields if AIPO uses them for reason/standards.

- [x] Task 3: Event payload and flow handoff (AC: #3)
  - [x] Build internal event struct: `initiative_key`, `new_status`, `reporter_slack_id` (or email), `approval_metadata` (reason, standards, etc.).
  - [x] Invoke `flows/status_notify.py` (or placeholder) to hand off to Stories 4.2–4.4. For 4.1: enqueue or call stub that logs event.
  - [x] Do NOT implement full Slack message content (4.2–4.4). 4.1 only: receive event → enrich → hand off.

- [x] Task 4: Retry and queue for failed deliveries (AC: #4)
  - [x] If status_notify (Slack send) fails: use queue (SQS) or in-memory retry with backoff for MVP.
  - [x] Architecture recommends SQS for retries. MVP: log failure and retry 2–3 times with exponential backoff; document SQS for prod.
  - [x] Audit log: `slack_send` (or equivalent) with status, resource_id (initiative key).

- [x] Task 5: Tests (AC: all)
  - [x] Test webhook receiver: mock POST with Jira payload; assert filtering (AIPO, Approved/Declined), parsing.
  - [x] Test get_issue: mock Jira GET; assert reporter extraction.
  - [x] Test reporter→Slack mapping: mock users.lookupByEmail.
  - [x] Ruff check and format; pytest.

## Dev Notes

### Developer Context

**Epic 4 objective:** Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps. Story 4.1 is the foundation: detect Jira status changes and prepare event data for Stories 4.2–4.4 (approval message, rejection message, generic status update).

**Story placement:** First story in Epic 4. Story 4.1: detection + event handoff. Story 4.2: approval Block Kit. Story 4.3: rejection Block Kit. Story 4.4: generic status message.

**FRs covered:** FR8, FR9, FR10 (Jira status changes reflected in Slack; approval/rejection messages).

**Critical constraint:** Do NOT implement full Slack message content or Block Kit for approval/rejection. That is Stories 4.2–4.4. Story 4.1 only: receive Jira event → parse → enrich (reporter, metadata) → hand off to status_notify flow (stub or minimal implementation).

**Entry point:** Jira webhook POST to bot’s HTTP endpoint. Architecture: `tools/jira/webhook_handler.py` receives request, validates, parses, calls `flows/status_notify.run_status_notify(event)`.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── tools/
│   └── jira/
│       ├── client.py           # ADD: get_issue(key) to fetch reporter, status, metadata
│       └── webhook_handler.py  # NEW: HTTP handler for Jira webhooks, payload parsing, filtering
├── flows/
│   └── status_notify.py        # NEW: stub or minimal impl; receives event, will be expanded in 4.2–4.4
├── app.py                      # MODIFY: add HTTP route for webhook (if using Flask/Starlette) or document Lambda/API Gateway
└── tests/
    └── tools/
        └── jira/
            └── test_webhook_handler.py  # NEW
```

**Alignment with architecture.md:** Architecture specifies `tools/jira/webhook_handler.py` (Jira → SQS → Lambda or ECS task), `flows/status_notify.py`. [Source: architecture.md#Requirements to Structure Mapping]. "Jira → Slack events: Webhooks vs polling TBD. Queue (e.g. SQS) for retries recommended." [Source: architecture.md#API & Communication Patterns].

**Note:** Bolt for Python uses Socket Mode by default. Webhooks require a public HTTP endpoint. Options: (1) Add Flask/Starlette alongside Bolt for webhook route, (2) Separate Lambda + API Gateway for webhook, (3) Use ngrok for local dev. Document chosen approach.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Jira webhook** | Jira Cloud: Settings > System > WebHooks. Event: "Issue Updated" or "Issue updated". JQL scope: `project = AIPO AND issuetype = Initiative`. POST to bot URL with JSON payload. |
| **Webhook payload** | Contains `issue.key`, `changelog` (items with `field=status`, `toString` = new status), `user`, `timestamp`. May include `issue.fields` in expanded form. |
| **Status filter** | Only process when new status is "Approved" or "Declined". Ignore Backlog, In Progress, etc. (Story 4.4 will handle generic status). |
| **Reporter** | `GET /rest/api/3/issue/{key}` returns `fields.reporter` with `accountId`, `emailAddress`, `displayName`. Use email for Slack lookup. |
| **Slack user lookup** | `users.lookupByEmail` (Slack API) with reporter email → `user.id` for DM. If not found: log, optionally post to channel or skip. |
| **Approval metadata** | AIPO may use resolution, comment, or custom fields for rejection reason, standards. Inspect issue fields; pass through to status_notify. |
| **Retry** | On Slack send failure: retry 2–3x with exponential backoff. Document SQS for production. |

### Architecture Compliance

- **Jira → Slack:** Webhook receiver → status_notify flow. Queue for retries. [Source: architecture.md#API & Communication Patterns]
- **Bot service account:** Jira GET issue uses bot credentials (same as create_issue). [Source: architecture.md#Authentication & Security]
- **Audit logging:** Log `slack_send` (or `status_notify`) with action, actor_id, resource_id, status. [Source: architecture.md#Format Patterns]
- **No DB:** Event processing is stateless; pass-through to flow. [Source: architecture.md#Data Architecture]

### Library/Framework Requirements

- **requests:** JiraClient already uses it. Add `get_issue` using `GET /rest/api/3/issue/{key}?fields=reporter,status,resolution,...`.
- **HTTP server:** Bolt uses Socket Mode. For webhook: add small HTTP server. Options: `flask`, `starlette`, or AWS Lambda + API Gateway. Prefer minimal (e.g. `starlette` or `aiohttp`) to avoid heavy framework.
- **slack_sdk:** `client.users_lookupByEmail(email=reporter_email)` for Slack user ID.

### File Structure Requirements

- **Create:** `tools/jira/webhook_handler.py`, `flows/status_notify.py`, `tests/tools/jira/test_webhook_handler.py`
- **Modify:** `tools/jira/client.py` (add get_issue), `app.py` (wire webhook route if HTTP server added)
- **Do NOT create:** Full Block Kit for approval/rejection (4.2, 4.3). Generic status message layout (4.4).
- **Do NOT modify:** `flows/ticket_creation.py`, `listeners/`, extraction, Jira create_issue logic.

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test webhook handler:** Mock HTTP POST with Jira webhook JSON; assert AIPO filter, status filter (Approved/Declined), parsing.
- **Test get_issue:** Mock Jira GET; assert reporter, status extraction.
- **Test reporter→Slack:** Mock users.lookupByEmail.
- Ruff check and format.

### Previous Story Intelligence

**From Story 3.4 (New Initiative Confirmation Block):**
- Block Kit pattern: section → context → divider → actions. Not used in 4.1 (message content is 4.2–4.4).
- flows/blocks/ has ticket_confirmation, discovery_result, dedup_warning. status_notify will add approval/rejection blocks in 4.2–4.4.

**From Story 3.3 (NL Extraction and Jira Ticket Creation):**
- `JiraClient.create_issue` returns `{key, id, url}`. Reporter is set from Slack user or bot.
- `flows/ticket_creation.py` has user_id (Slack) and passes actor_id. When creating ticket, reporter in Jira is set from extracted.Reporter or Slack user. Need inverse mapping: Jira reporter → Slack user for status notifications.
- `users.lookupByEmail` is the standard way to resolve Slack user from email. Store or derive reporter email from Jira.

**From Story 3.2, 2.x (Jira client, audit):**
- `JiraClient` uses `_session`, `audit_log`, `config.settings` (JIRA_BASE_URL, etc.). Same for get_issue.
- Audit actions: ticket_create, search, nl_extraction, error. Add `slack_send` or `status_notify` for this flow.

### Latest Tech Information

**Jira Cloud Webhooks:**
- Managed via Jira: Settings > System > WebHooks. Create webhook with URL, events ("Issue updated"), optional JQL (`project = AIPO`).
- Payload: JSON with `issue` (key, fields), `changelog` (items with field, fromString, toString), `user`.
- Async webhooks (Jira Data Center 10+): default and only option for high-volume. Cloud uses similar model.
- Ref: https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-webhooks/, https://support.atlassian.com/jira-cloud-administration/docs/manage-webhooks/

**Jira REST API — Get Issue:**
- `GET {base_url}/rest/api/3/issue/{key}?fields=reporter,status,resolution,comment`
- Reporter: `fields.reporter.accountId`, `emailAddress`, `displayName`. Use `emailAddress` for Slack lookup.

**Slack API — users.lookupByEmail:**
- `client.users_lookupByEmail(email="user@example.com")` returns user object with `id` (Slack user_id).
- Requires `users:read.email` scope. Bot must have this scope in manifest.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD (ai-internal-enablement-slack-bot-prd.md).
- Block templates: approval_notification, rejection_notification (4.2, 4.3), generic status (4.4). [Source: architecture.md, epics.md]

### References

- [Source: epics.md#Story 4.1 — Jira Status Change Detection]
- [Source: architecture.md#API & Communication Patterns — Jira → Slack events]
- [Source: architecture.md#Requirements to Structure Mapping — Approval, Rejection & Status Flow]
- [Source: tools/jira/client.py — JiraClient, create_issue, auth pattern]
- [Source: 3-3-nl-extraction-and-jira-ticket-creation.md — reporter mapping, Jira create]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented Jira webhook receiver at POST /jira/webhook (Starlette). Run `python webhook_server.py` or `uvicorn webhook_server:app --port 3000` alongside `app.py`; use ngrok for public URL.

### Change Log

- 2026-02-19: Story 4.1 implementation complete. Webhook handler, get_issue, status_notify flow, retry logic, tests.
- Added JiraClient.get_issue(key) for reporter, status, resolution extraction.
- status_notify enriches event with reporter email, Slack user ID (users_lookupByEmail), approval metadata.
- Retry: 3 attempts with exponential backoff; SQS recommended for production.
- All 205 tests pass; ruff check and format pass.
- 2026-02-19: Code review fixes. manifest.json: added users:read, users:read.email. webhook_server: added __main__ block. webhook_handler: asyncio.to_thread for non-blocking. status_notify: ADF-to-plain-text for comment body. Tests: exception-path coverage, no webhook_server import.

### File List

- sidekick-slack-bot/tools/jira/webhook_handler.py (NEW)
- sidekick-slack-bot/tools/jira/client.py (MODIFIED: add get_issue)
- sidekick-slack-bot/flows/status_notify.py (NEW)
- sidekick-slack-bot/webhook_server.py (NEW)
- sidekick-slack-bot/app.py (MODIFIED: docstring for webhook)
- sidekick-slack-bot/manifest.json (MODIFIED: users:read, users:read.email)
- sidekick-slack-bot/requirements.txt (MODIFIED: starlette, uvicorn, httpx)
- sidekick-slack-bot/tests/tools/jira/test_webhook_handler.py (NEW)
- sidekick-slack-bot/tests/tools/test_jira_create.py (MODIFIED: TestGetIssue)
- sidekick-slack-bot/tests/flows/test_status_notify.py (NEW)
