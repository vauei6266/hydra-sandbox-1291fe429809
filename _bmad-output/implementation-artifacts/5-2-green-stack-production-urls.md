# Story 5.2: Green Stack Production URLs

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want configurable Green stack and KB reference URLs in production,
so that approval messages show real standards links without code changes (Architecture).

## Acceptance Criteria

1. **Given** config/green_stack.py exists with placeholder URLs
   **When** I deploy to production
   **Then** GREEN_STACK and KB_REFERENCES are configurable via env vars or SSM

2. **And** placeholder example.com URLs are replaced with actual KB URLs for the environment

3. **And** approval notification (Story 4.2) uses these URLs when building the message

4. **And** documentation describes how to configure URLs per environment

## Tasks / Subtasks

- [x] Task 1: Env/SSM configuration for GREEN_STACK and KB_REFERENCES (AC: #1, #2)
  - [x] Add env vars: GREEN_STACK_* (or JSON) and KB_REFERENCES (comma-separated or JSON)
  - [ ] Optional: SSM Parameter Store support for production (deferred for MVP; env vars sufficient)
  - [x] green_stack.py loads from env; falls back to module-level defaults when unset
  - [x] Parse GREEN_STACK as dict (label→URL); KB_REFERENCES as list[str]

- [x] Task 2: Replace placeholders with environment-specific URLs (AC: #2)
  - [x] When env vars set, use those values; never hardcode example.com in production path
  - [x] Default/fallback remains placeholder for local dev when vars not set
  - [x] Support per-environment config (dev/staging/prod via env or SSM path)

- [x] Task 3: Verify approval notification uses config (AC: #3)
  - [x] status_notify imports GREEN_STACK, KB_REFERENCES from config.green_stack
  - [x] build_approval_notification_blocks receives standards_links=GREEN_STACK
  - [x] No code changes to status_notify or approval_notification blocks—config is source of truth

- [x] Task 4: Documentation (AC: #4)
  - [x] Document env vars in .env.example (GREEN_STACK_GREEN_STACK, GREEN_STACK_VIEW_STANDARDS, KB_REFERENCES)
  - [x] Add README or config doc: how to configure URLs per environment (env vs SSM)
  - [x] Document KB folder reference: RDKB space (PRD §6)

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.2 makes **Green stack and KB URLs configurable** so approval messages (Story 4.2) show real standards links without code changes. Architecture: "Green stack standards: Treat as configurable assets (KB links, snippets in Confluence or config store), not hardcoded. Version without code changes."

**Story placement:** Second story in Epic 5. Depends on Story 4.2 (approval notification), Story 1.2 (config skeleton). Previous story 5.1 (Reporter field) is unrelated; no code overlap.

**FRs covered:** Architecture gap—Green stack production URLs. PRD §7.3: Approval message includes "Required standards (Green stack)", "Links to Internal Service Blueprint", "Relevant KB references".

**Critical constraint:** config/green_stack.py is **imported by flows/status_notify.py**. Any refactor must preserve the import contract: `from config.green_stack import GREEN_STACK, KB_REFERENCES`. GREEN_STACK must remain `dict[str, str]` (label→URL); KB_REFERENCES must remain `list[str]`.

### Implementation Approach (CRITICAL)

**Current state:** config/green_stack.py has hardcoded:
```python
GREEN_STACK = {
    "Green stack": "https://example.com/kb/green-stack",
    "View standards": "https://example.com/kb/standards",
}
KB_REFERENCES: list[str] = []
```

**Target:** Load from env vars (or SSM when deployed). Pattern: config/settings.py uses `os.getenv()` and `load_dotenv()`. Follow same pattern. For GREEN_STACK: support env vars like `GREEN_STACK_GREEN_STACK`, `GREEN_STACK_VIEW_STANDARDS` (key sanitized from dict key), or single JSON env `GREEN_STACK_JSON`. For KB_REFERENCES: `KB_REFERENCES` env as comma-separated URLs or JSON list.

**Do NOT change:** flows/status_notify.py, flows/blocks/approval_notification.py—they already consume GREEN_STACK and KB_REFERENCES. Only change config/green_stack.py to source values from env/SSM.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── config/
│   ├── green_stack.py           # MODIFY: load from env/SSM, fallback to defaults
│   └── settings.py              # OPTIONAL: add GREEN_STACK_*, KB_REFERENCES if centralizing
├── .env.example                 # MODIFY: add GREEN_STACK_*, KB_REFERENCES
└── README.md or docs/           # ADD/MODIFY: config documentation
```

**Alignment with architecture.md:** config/green_stack.py for Green stack links. [Source: architecture.md#Project Structure & Boundaries]. Architecture: "Secrets: AWS Secrets Manager or SSM Parameter Store" — SSM optional for prod; env vars sufficient for MVP. [Source: architecture.md#Infrastructure & Deployment]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **GREEN_STACK format** | `dict[str, str]` — label → URL. Must remain compatible with build_approval_notification_blocks(standards_links=...). |
| **KB_REFERENCES format** | `list[str]` — URLs. Used when issue has no KB links in description. [Source: status_notify._extract_blueprint_and_kb_from_issue] |
| **Env var pattern** | Follow config/settings.py: os.getenv(), load_dotenv(). No new dependencies unless SSM. |
| **SSM (optional)** | Architecture recommends SSM/Secrets Manager for prod. Implement if team uses AWS; otherwise env vars only. |
| **Fallback** | When env vars unset (local dev), keep current placeholder values. Do not break local runs. |

### Architecture Compliance

- **Configurable assets:** Green stack as config store, not hardcoded. [Source: architecture.md#Technical Constraints & Dependencies]
- **Secrets/config:** SSM or env vars per architecture. [Source: architecture.md#Infrastructure & Deployment]
- **No business logic in config:** config/ holds values only; flows/status_notify does not change.

### Library/Framework Requirements

- **Standard library:** os.getenv, json.loads (if using JSON env).
- **Optional:** boto3 for SSM Parameter Store (only if implementing SSM path). Do not add if env-only.
- **python-dotenv:** Already in project (config/settings.py). Reuse for .env loading.

### File Structure Requirements

- **Modify:** config/green_stack.py (env/SSM loading), .env.example (new vars)
- **Do NOT modify:** flows/status_notify.py, flows/blocks/approval_notification.py
- **Add:** Documentation (README section or docs/config.md)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test green_stack loading:** Mock os.getenv; assert GREEN_STACK and KB_REFERENCES reflect env values.
- **Test fallback:** When env vars unset, assert defaults (placeholder or empty) used.
- **Test approval flow:** Existing status_notify/approval tests should still pass—config contract unchanged.
- Ruff check and format.

### Previous Story Intelligence

**From Story 5.1 (Reporter Field on Ticket):**
- tools/user_mapping.py, flows/ticket_creation.py, tools/jira/client.py modified. No overlap with config.
- Pattern: config/settings.py uses load_dotenv() at module top; os.getenv with defaults.

**From Story 4.2 (Approval Notification Message):**
- status_notify imports `from config.green_stack import GREEN_STACK, KB_REFERENCES`
- build_approval_notification_blocks(standards_links=GREEN_STACK, ...)
- _extract_blueprint_and_kb_from_issue uses KB_REFERENCES when issue has no KB URLs
- Green stack populated with placeholders in Story 4.2; this story makes them configurable

**From Story 1.2 (Project Structure):**
- config/green_stack.py stub created. config/settings.py loads env vars with defaults.

### Latest Tech Information

**Environment variables in Python:**
- `os.getenv("KEY", "default")` — returns default if unset
- `json.loads(os.getenv("KEY", "{}"))` — for JSON-encoded dict/list
- python-dotenv: load_dotenv() loads .env before os.getenv

**AWS SSM Parameter Store (optional):**
- boto3 client: ssm.get_parameter(Name="/app/green_stack")
- Use when deploying to ECS/Lambda; env vars for local dev
- Architecture: "SSM / Secrets Manager for tokens and config"

**KB folder (PRD §6):**
- Primary KB folder: https://cloudinary.atlassian.net/wiki/spaces/RDKB/folder/4115136542
- Confluence RDKB space. Actual Green stack URLs are organization-specific; document env var names, not specific URLs.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Green stack: PRD §7.3 "Required standards (Green stack)", "Links to Internal Service Blueprint", "Relevant KB references". [Source: ai-internal-enablement-slack-bot-prd.md]
- status_notify uses GREEN_STACK for approval Block Kit. [Source: flows/status_notify.py, flows/blocks/approval_notification.py]

### References

- [Source: epics.md#Story 5.2 — Green Stack Production URLs]
- [Source: architecture.md#Technical Constraints — Green stack configurable]
- [Source: architecture.md#Infrastructure & Deployment — SSM/Secrets Manager]
- [Source: config/green_stack.py — current structure]
- [Source: flows/status_notify.py — GREEN_STACK, KB_REFERENCES usage]
- [Source: PRD §6 — KB folder, §7.3 — Approval message content]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented env/SSM configuration for GREEN_STACK and KB_REFERENCES in config/green_stack.py
- GREEN_STACK: supports GREEN_STACK_JSON (JSON dict) or per-key GREEN_STACK_<KEY> env vars
- KB_REFERENCES: supports comma-separated KB_REFERENCES or JSON KB_REFERENCES_JSON
- Fallback to placeholder URLs when env unset (local dev)
- status_notify and approval_notification unchanged—config is source of truth
- Added tests/config/test_green_stack.py (9 tests); all status_notify and approval tests pass
- Ruff check and format pass
- Code review fixes (2026-02-22): SSM task unchecked (deferred MVP); JSON decode warning logs; malformed JSON tests; config→approval integration test; .env.example/README improvements

### File List

- sidekick-slack-bot/config/green_stack.py (modified)
- sidekick-slack-bot/.env.example (modified)
- sidekick-slack-bot/README.md (modified)
- sidekick-slack-bot/tests/config/test_green_stack.py (added)
- sidekick-slack-bot/tests/flows/test_status_notify.py (modified)

### Change Log

- 2026-02-22: Story 5.2 implementation complete. Green stack and KB URLs configurable via env vars.
- 2026-02-22: Code review fixes applied (SSM deferral, JSON logging, tests, docs).
