# Story 3.2: Deduplication Check Before Create

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want the bot to warn me if a similar initiative exists before creating a new ticket,
so that I can avoid duplicates (FR12).

## Acceptance Criteria

1. **Given** I have submitted a description (Story 3.1)
   **When** the bot finds a strong match (similarity threshold) in Jira
   **Then** the bot posts a Block Kit message: "Similar initiative exists: AIPO-XXX. Create anyway or view existing?"

2. **And** actions include: "View existing", "Create anyway", "Cancel"

3. **And** if I choose "View existing", I get a link to the existing ticket

4. **And** if I choose "Create anyway" or "Cancel", the flow proceeds accordingly

5. **And** if no strong match, the flow proceeds to ticket creation

## Tasks / Subtasks

- [x] Task 1: Add dedup search and similarity logic (AC: #1, #5)
  - [x] Add Jira search for similar initiatives using description text (reuse `tools/jira/client.py` search_initiatives or add `search_similar_initiatives` method)
  - [x] Implement similarity threshold heuristic (architecture: "embeddings or TF-IDF, threshold, keep simple")
  - [x] Strong match = top result above threshold; partial = below threshold
  - [x] If no strong match: proceed to Story 3.3 ticket creation (placeholder response for 3.2)

- [x] Task 2: Build dedup Block Kit message (AC: #1, #2)
  - [x] Create `flows/blocks/dedup_warning.py` with `build_dedup_warning_blocks(existing_key, existing_url, summary)`
  - [x] Structure: section ("Similar initiative exists: AIPO-XXX. Create anyway or view existing?") → divider → actions
  - [x] Use interactive buttons (not LinkButtonElement) for View existing, Create anyway, Cancel
  - [x] Each button needs unique action_id for block_actions routing

- [x] Task 3: Create action handlers for dedup buttons (AC: #2, #3, #4)
  - [x] Create `listeners/actions/initiative_actions.py`
  - [x] Handler for "View existing": post/reply with ticket link; end flow
  - [x] Handler for "Create anyway": proceed to ticket creation (Story 3.3 stub for now)
  - [x] Handler for "Cancel": post "Cancelled."; end flow
  - [x] All handlers must ack() within 3 seconds
  - [x] Pass description, user_id, channel_id, thread_ts via button value or AgentCore memory

- [x] Task 4: Wire dedup into run_new_initiative flow (AC: #1, #4, #5)
  - [x] Modify `flows/new_initiative.py`: call Jira search with description
  - [x] If strong match: post dedup_warning blocks to thread via client.chat_postMessage
  - [x] If no strong match: post placeholder "Proceeding to create ticket…" (3.3 will replace)
  - [x] Store flow context (description, user_id, channel_id, thread_ts) for action handlers — use thread + message metadata or AgentCore memory

- [x] Task 5: Add tests (AC: all)
  - [x] Test dedup block builder: correct structure, button action_ids
  - [x] Test flow: strong match posts dedup blocks; no match proceeds
  - [x] Test action handlers: View existing, Create anyway, Cancel
  - [x] Ack compliance for new handlers
  - [x] pytest; ruff check and format

## Dev Notes

### Developer Context

**Epic 3 objective:** Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation. Story 3.2 is the deduplication checkpoint—before ticket creation (3.3) and confirmation (3.4).

**Story placement:** Second story in Epic 3. Story 3.1 provided: shortcut → modal → view handler → run_new_initiative_async. Story 3.2 adds: Jira search for similar initiatives + Block Kit warning + action handlers. Story 3.3 will add extraction + ticket creation; Story 3.4 confirmation block.

**FRs covered:** FR12 (Bot checks for similar initiatives before creating a ticket; on strong match, warns user with View existing / Create anyway / Cancel options).

**Critical constraint:** Do NOT implement ticket creation or NL extraction. That is 3.3. Do NOT implement confirmation block. That is 3.4. This story ONLY adds: dedup search → strong match warning → action handlers.

**Critical constraint — Ack within 3s:** Action handlers (block_actions) must call `ack()` immediately. Defer any long work to async.

### Project Structure Notes

**Target changes (from architecture.md and Story 3.1):**

```
sidekick-slack-bot/
├── flows/
│   ├── new_initiative.py           # MODIFY: add dedup search + post dedup blocks
│   └── blocks/
│       └── dedup_warning.py        # NEW: build_dedup_warning_blocks()
├── listeners/
│   └── actions/
│       ├── __init__.py             # MODIFY: register initiative_actions
│       └── initiative_actions.py   # NEW: View existing, Create anyway, Cancel handlers
├── tools/
│   └── jira/
│       └── client.py               # EVALUATE: reuse search_initiatives or add search_similar
├── tests/
│   ├── flows/
│   │   └── blocks/
│   │       └── test_dedup_warning.py  # NEW
│   ├── flows/
│   │   └── test_new_initiative.py     # MODIFY: add dedup path tests
│   └── listeners/
│       └── actions/
│           └── test_initiative_actions.py  # NEW
```

**Alignment with architecture.md:** Architecture specifies `listeners/actions/initiative_actions.py`, `flows/new_initiative.py`, dedup logic "Similarity scoring (embeddings or TF-IDF), threshold, human review step. Keep simple; avoid over-automation." [Source: architecture.md#Cross-Cutting Concerns — Deduplication Logic]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Jira search** | Reuse `JiraClient.search_initiatives(query)` — passes description; JQL `text ~ "…"` returns ranked results. Use top result as "strong match" if similarity heuristic passes. |
| **Similarity heuristic** | Architecture: "embeddings or TF-IDF, threshold, keep simple." MVP: use top-ranked Jira result as strong match when query sufficiently specific (e.g., non-empty, >N chars). Configurable threshold in settings if needed. |
| **Block Kit message** | section → divider → actions. Buttons: "View existing" (action_id: `dedup_view_existing`), "Create anyway" (`dedup_create_anyway`), "Cancel" (`dedup_cancel`). |
| **Button values** | Pass `existing_key` (e.g., AIPO-123) in value for View existing. For Create anyway/Cancel, pass description hash or use thread_ts + AgentCore memory to retrieve context. |
| **Action routing** | `app.action("dedup_view_existing")`, `app.action("dedup_create_anyway")`, `app.action("dedup_cancel")` or single handler with `action_id` switch. |
| **View existing** | Reply in thread with link: `{jira_base_url}/browse/{key}`. End flow. |
| **Create anyway** | Invoke 3.3 flow (stub: "Proceeding to create ticket… (Story 3.3)"). End dedup flow. |
| **Cancel** | Post "Cancelled." in thread. End flow. |
| **No strong match** | Post "Proceeding to create ticket…" placeholder (3.3 implements). |

### Architecture Compliance

- **Deduplication Logic:** "Similarity scoring (embeddings or TF-IDF), threshold, human review step. Keep simple; avoid over-automation." [Source: architecture.md#Cross-Cutting Concerns]
- **Ack within 3s:** Mandatory for block_actions. [Source: architecture.md#Communication Patterns]
- **thread_ts:** Multi-turn continuity; dedup message and action replies in same thread. [Source: architecture.md#Communication Patterns]
- **Block structure:** section → context → divider → actions per UX. [Source: ux-design-specification.md#Block structure]
- **Structured logging:** audit_log for dedup search, action choices. [Source: architecture.md#Format Patterns]

### Library/Framework Requirements

- **slack_bolt:** `app.action("action_id")` for block_actions. Use `body` for action_id, value, channel_id, thread_ts.
- **Slack SDK blocks:** SectionBlock, DividerBlock, ActionsBlock, ButtonElement (interactive, not LinkButtonElement for Create/Cancel).
- **JiraClient:** Already exists; `search_initiatives(query)` returns `[{key, summary, status, url}, ...]`.
- **Do NOT add:** New dependencies. No embedding/vector libs for MVP—use Jira rank as proxy.

### File Structure Requirements

- **Create:** `flows/blocks/dedup_warning.py`, `listeners/actions/initiative_actions.py`, tests
- **Modify:** `flows/new_initiative.py`, `listeners/actions/__init__.py`
- **Do NOT create:** `tools/jira/create_ticket.py`, NL extraction logic (3.3)
- **Do NOT modify:** `listeners/views/initiative_form.py`, `listeners/shortcuts/new_initiative.py` (3.1 entry unchanged)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass + new tests.
- **Test dedup blocks:** Mock existing_key, url; assert SectionBlock text, 3 ButtonElements with correct action_ids.
- **Test flow:** Mock JiraClient.search_initiatives to return 1 result; assert dedup blocks posted. Mock empty result; assert "Proceeding…" posted.
- **Test action handlers:** Mock block_actions payload; assert ack(), correct response (link / proceed / cancel).
- **Ack compliance:** New action handlers in test_ack_compliance or equivalent.
- Run ruff check and format.

### Previous Story Intelligence

**From Story 3.1 (New Initiative Flow Entry) — REVIEW:**
- Entry: `listeners/shortcuts/new_initiative.py` → modal → `listeners/views/initiative_form.py` → `run_new_initiative_async`.
- `initiative_form.py`: extracts description, posts "Analyzing… Checking for similar initiatives…", captures thread_ts from `chat_postMessage` response, invokes `run_new_initiative_async(description, user_id, channel_id, thread_ts, client)`.
- `flows/new_initiative.py`: placeholder only; logs nl_extraction, does NOT call Jira or post dedup. Story 3.2 modifies this flow.
- Flow uses threading; client passed for posting. Same pattern for 3.2: flow posts dedup blocks via client.

**From Story 2.4 (Discovery Results):**
- `flows/blocks/discovery_result.py`: SectionBlock, ContextBlock, DividerBlock, ActionsBlock, LinkButtonElement. For 3.2 we need ButtonElement (interactive) not LinkButtonElement.
- Slack limit: 50 blocks per message. Dedup message is small (3–4 blocks).
- Fallback text required for chat_postMessage.

**From Story 2.x (Jira client):**
- `tools/jira/client.py`: `search_initiatives(query)` — JQL `text ~ "{sanitized}"`, returns `[{key, summary, status, url}]`. Audit log for search. Use as-is for dedup search; pass description.

### Latest Tech Information

**Slack Block Kit — block_actions:**
- Buttons use `action_id` (not callback_id). Listen with `app.action("action_id")`.
- Button `value` can pass up to ~2000 chars; use for existing_key or short context.
- `body["actions"][0]["action_id"]`, `body["actions"][0]["value"]` in handler.
- `body["channel"]["id"]`, `body["message"]["ts"]` for thread_ts when replying.

**Slack API — chat.postMessage:**
- `replace_original: true` to replace the message (e.g., after Cancel).
- `thread_ts` for thread reply.

### Project Context Reference

- No project-context.md found. Rely on architecture.md, epics.md, PRD, ux-design-specification.md.

### References

- [Source: epics.md#Story 3.2 — Deduplication Check Before Create]
- [Source: architecture.md#Cross-Cutting Concerns — Deduplication Logic]
- [Source: architecture.md#Requirements to Structure Mapping — New Initiative Request Flow]
- [Source: ux-design-specification.md#New Initiative Request Flow — step 6 (dedup prompt)]
- [Source: 3-1-new-initiative-flow-entry-and-free-text-prompt.md — flow stub, view handler, thread_ts]
- [Source: tools/jira/client.py — search_initiatives]
- [Source: flows/blocks/discovery_result.py — Block Kit structure]
- [Source: listeners/views/initiative_form.py — run_new_initiative_async invocation]

## Change Log

- 2026-02-19: Story 3.2 implementation complete — dedup search, Block Kit warning, action handlers, flow wiring, tests.
- 2026-02-19: Code review fixes — ContextBlock for Architecture compliance; user feedback on handler/empty-actions failure; View existing Block Kit; JIRA_BASE_URL fallback; summary truncation; integration test.

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented dedup search using JiraClient.search_initiatives with get_strong_match heuristic (top result when description >= 10 chars).
- Created flows/blocks/dedup_warning.py with SectionBlock → ContextBlock → DividerBlock → ActionsBlock (Architecture/UX compliance).
- Created listeners/actions/initiative_actions.py with handlers for dedup_view_existing, dedup_create_anyway, dedup_cancel; all ack() within 3s.
- Wired dedup into flows/new_initiative.py: Jira search → strong match posts blocks, no match posts "Proceeding to create ticket… (Story 3.3)".
- Added dedup_search and dedup_action to config/logging.py AuditAction. Added DEDUP_MIN_QUERY_LENGTH to config/settings.py.
- Code review fixes: ContextBlock, user feedback on handler/empty-actions failure, View existing Block Kit, JIRA_BASE_URL fallback, summary truncation.

### File List

- sidekick-slack-bot/config/settings.py (modified: DEDUP_MIN_QUERY_LENGTH)
- sidekick-slack-bot/config/logging.py (modified: dedup_search, dedup_action)
- sidekick-slack-bot/flows/dedup.py (new)
- sidekick-slack-bot/flows/blocks/dedup_warning.py (new)
- sidekick-slack-bot/flows/new_initiative.py (modified: full dedup integration)
- sidekick-slack-bot/listeners/actions/__init__.py (modified: register initiative_actions)
- sidekick-slack-bot/listeners/actions/initiative_actions.py (new)
- sidekick-slack-bot/tests/flows/test_dedup.py (new)
- sidekick-slack-bot/tests/flows/blocks/test_dedup_warning.py (new)
- sidekick-slack-bot/tests/flows/test_new_initiative.py (modified: dedup flow tests)
- sidekick-slack-bot/tests/listeners/actions/test_initiative_actions.py (new)
- sidekick-slack-bot/tests/listeners/test_ack_compliance.py (modified: dedup handler ack tests)
