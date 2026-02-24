# Story 3.4: New Initiative Confirmation Block

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to receive a Slack confirmation with the ticket link and summary after my initiative is created,
so that I know it succeeded and can open the ticket (FR7).

## Acceptance Criteria

1. **Given** a Jira ticket was created (Story 3.3)
   **When** the bot posts the confirmation
   **Then** it uses Block Kit with expanded layout: section (summary) → context (metadata) → divider → actions

2. **And** the block includes: ticket key, summary, status

3. **And** actions include "Open AIPO-XXX" link

4. **And** related initiatives are listed if any

5. **And** a duplication note is included if partial overlap was flagged

## Tasks / Subtasks

- [x] Task 1: Create ticket confirmation Block Kit builder (AC: #1, #2, #3)
  - [x] Add `flows/blocks/ticket_confirmation.py` with `build_ticket_confirmation_blocks(...)`
  - [x] Structure: section (summary) → context (ticket key, status) → divider → actions (LinkButtonElement "Open AIPO-XXX")
  - [x] Inputs: ticket_key, ticket_url, summary, status, related_initiatives, has_duplication_note
  - [x] Return (blocks, fallback_text) per existing pattern (discovery_result.py, dedup_warning.py)

- [x] Task 2: Wire confirmation block into ticket creation flow (AC: all)
  - [x] Modify `flows/ticket_creation.py`: replace `chat_postMessage(text=msg)` with `chat_postMessage(blocks=..., text=fallback)`
  - [x] Pass ticket_key, ticket_url, extracted.summary, status (from Jira result or default), related_initiatives, has_duplication_note
  - [x] Ensure JiraClient.create_issue returns status if available; else use "Created" or similar
  - [x] Ensure related_initiatives and potential-duplicate label state are available in run_ticket_creation

- [x] Task 3: Related initiatives and duplication note (AC: #4, #5)
  - [x] In confirmation block builder: if related_initiatives non-empty, add context or section listing them (e.g. "Related: AIPO-101, AIPO-102")
  - [x] If has_duplication_note=true (potential-duplicate label), add context: "Potential overlap with existing initiatives — review suggested"
  - [x] Respect copy guidelines: short headings ≤60 chars, plain language

- [x] Task 4: Tests (AC: all)
  - [x] Test block builder: assert section → context → divider → actions structure
  - [x] Test with/without related initiatives, with/without duplication note
  - [x] Test flow wiring: run_ticket_creation posts Block Kit (not plain text)
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 3 objective:** Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation. Story 3.4 completes the New Initiative flow by replacing the simple text success message in Story 3.3 with a proper Block Kit confirmation per FR7.

**Story placement:** Fourth and final New Initiative story. Story 3.1: entry + capture. Story 3.2: dedup check. Story 3.3: extraction + Jira create + plain-text success. Story 3.4: replace that plain text with Block Kit expanded layout.

**FRs covered:** FR7 (Bot posts Slack confirmation with ticket link, summary of extracted info, and linked related initiatives).

**Critical constraint:** Story 3.3 intentionally posts plain text "Ticket created: AIPO-XXX URL". This story REPLACES that with Block Kit. Do NOT change extraction, Jira create, or dedup logic. Only change the success-message posting in `flows/ticket_creation.py`.

**Entry point:** `flows/ticket_creation.run_ticket_creation` — after `jira.create_issue` succeeds, it currently calls `client.chat_postMessage(channel=..., thread_ts=..., text=msg)`. Replace with block builder + `chat_postMessage(blocks=..., text=fallback)`.

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── flows/
│   ├── blocks/
│   │   ├── ticket_confirmation.py   # NEW: Block Kit builder for confirmation
│   │   └── ... (existing: dedup_warning.py, discovery_result.py)
│   └── ticket_creation.py           # MODIFY: use ticket_confirmation blocks instead of plain text
└── tests/
    └── flows/
        └── blocks/
            └── test_ticket_confirmation.py  # NEW: block builder tests
```

**Alignment with architecture.md:** Architecture specifies Block templates `ticket_confirmation`. [Source: architecture.md#Requirements to Structure Mapping]. UX Design: "New Initiative confirmation → Expanded: full ticket summary, metadata, extraction note". [Source: ux-design-specification.md#Design Direction]. Block structure: section → context → divider → actions. [Source: epics.md, ux-design-specification.md].

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Block Kit structure** | section (summary) → context (metadata) → divider → actions. Same pattern as discovery_result.py, dedup_warning.py. |
| **Section content** | Ticket summary (extracted.summary). Truncate if needed (Slack limit ~3000 chars; use ~500 for display per dedup_warning pattern). |
| **Context content** | Ticket key, status. Format: "AIPO-XXX · Status" or similar. |
| **Actions** | LinkButtonElement text="Open AIPO-XXX", url=ticket_url. Use ticket_key for button text. |
| **Related initiatives** | If related_initiatives non-empty: add ContextBlock or second context line: "Related: AIPO-101, AIPO-102" (or links if available). Limit to 5 per discovery_result pattern. |
| **Duplication note** | If has_duplication_note (from potential-duplicate label): add context: "Potential overlap — review suggested" or similar. |
| **Fallback text** | For notifications: "Ticket created: AIPO-XXX" (existing behavior). |

### Architecture Compliance

- **Block Kit:** All responses use Block Kit; structure section → context → divider → actions. [Source: architecture.md, epics.md]
- **Expanded layout:** "Compact for Discovery; expanded for confirmations." [Source: ux-design-specification.md#Design Direction]
- **Ack within 3s:** Confirmation is posted after ticket creation (already in background thread). No change to ack behavior. [Source: architecture.md#Communication Patterns]
- **Audit logging:** ticket_create audit already in ticket_creation.py. No new audit needed for confirmation. [Source: architecture.md#Format Patterns]

### Library/Framework Requirements

- **slack_sdk.models.blocks:** SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement, MarkdownTextObject, PlainTextObject — same as discovery_result.py, dedup_warning.py. No new dependencies.
- **Slack Block Kit:** 50 blocks per message limit. Confirmation block is small (section + context + divider + actions + optional related/duplication context). Well within limit.

### File Structure Requirements

- **Create:** `flows/blocks/ticket_confirmation.py`, `tests/flows/blocks/test_ticket_confirmation.py`
- **Modify:** `flows/ticket_creation.py` (replace plain text with block builder call)
- **Do NOT create:** New flows, new listeners, new tools
- **Do NOT modify:** `tools/jira/client.py`, `flows/new_initiative.py`, `listeners/actions/initiative_actions.py`, extraction, dedup logic

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test block builder:** Mock inputs; assert block structure; assert section has summary, context has key+status, actions has link.
- **Test flow:** Mock Jira create_issue to return key+url; assert chat_postMessage called with blocks (not just text).
- Ruff check and format.

### Previous Story Intelligence

**From Story 3.3 (NL Extraction and Jira Ticket Creation):**
- `run_ticket_creation` in `flows/ticket_creation.py` does: extract → search related initiatives → search KB → create ticket → post `text=msg` with "Ticket created: AIPO-XXX URL".
- `result` from `jira.create_issue` has: `key`, `url`. Status may need to be fetched or defaulted.
- `related_initiatives` is built before create (list of dicts with key, summary, url). Pass to confirmation.
- `labels` includes "potential-duplicate" when `dedup_results` non-empty. Use that to set `has_duplication_note`.
- Both entry points (no dedup, Create anyway) invoke `run_ticket_creation`; confirmation is posted in same thread.
- Files: ticket_creation.py, tools/jira/client.py, tools/extraction/extractor.py.

**From Story 3.2 (Deduplication):**
- Block structure: section → context → divider → actions. _blocks_to_dicts pattern for API.
- MAX_SUMMARY_DISPLAY_LEN = 500 for section text truncation.
- Use `LinkButtonElement` for external links (Jira), not ButtonElement (those are for action handlers).

**From Story 2.4 (Discovery Results):**
- `build_discovery_blocks` returns `(blocks, fallback)`. Same pattern for ticket_confirmation.
- SectionBlock(text=MarkdownTextObject(text=...)), ContextBlock(elements=[...]), DividerBlock(), ActionsBlock(elements=[LinkButtonElement(...)]).

### Latest Tech Information

**Slack Block Kit — Python SDK:**
- `slack_sdk.models.blocks`: SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement, MarkdownTextObject, PlainTextObject.
- LinkButtonElement(text="Open AIPO-123", url="https://...") for external links.
- 50 blocks per message; confirmation uses ~4–6 blocks typically.
- Block Kit Builder: https://app.slack.com/block-kit-builder for visual prototyping.

**Jira REST API — Issue response:**
- create_issue typically returns `key`, `self`, `id`. URL = `{JIRA_BASE_URL}/browse/{key}`. Status may require GET /rest/api/3/issue/{key} to fetch; for MVP, use "Created" or omit if not in create response.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD (ai-internal-enablement-slack-bot-prd.md), ux-design-specification.md.
- Block templates: discovery_result, ticket_confirmation, approval_notification, rejection_notification. [Source: architecture.md, ux-design-specification.md]

### References

- [Source: epics.md#Story 3.4 — New Initiative Confirmation Block]
- [Source: ux-design-specification.md#Design Direction — New Initiative confirmation → Expanded]
- [Source: architecture.md#Block templates ticket_confirmation]
- [Source: flows/blocks/discovery_result.py — section→context→divider→actions structure]
- [Source: flows/blocks/dedup_warning.py — _blocks_to_dicts, MAX_SUMMARY_DISPLAY_LEN]
- [Source: flows/ticket_creation.py — run_ticket_creation, current text success message]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented ticket confirmation Block Kit builder per AC #1–#5. Structure: section (summary) → context (key, status) → optional related/duplication context → divider → actions (Open AIPO-XXX). Wired into ticket_creation.py; status defaults to "Created" (Jira create response has no status). All 184 tests pass; ruff check passes.

### File List

- flows/blocks/ticket_confirmation.py (new)
- flows/ticket_creation.py (modified)
- tests/flows/blocks/test_ticket_confirmation.py (new)
- tests/flows/test_ticket_creation.py (modified)

### Change Log

- 2026-02-19: Code review fixes (AI): fallback plain-text post on block failure; related initiatives as clickable links; progress-indicator fallback; added tests for ticket_url missing, client/channel guard, Create-anyway Block Kit
- 2026-02-19: Implemented Block Kit confirmation per Story 3.4 (ticket_confirmation builder, wiring, related initiatives, duplication note, tests)
