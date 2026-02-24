# Story 2.4: Discovery Results and Block Kit Response

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want to receive discovery results in Slack with clear labels (existing/partial/none) and links,
so that I know whether a solution exists and can act (FR2, FR3).

## Acceptance Criteria

1. **Given** the bot has Jira and KB search results (Stories 2.2, 2.3)
   **When** the bot posts the response
   **Then** it uses Block Kit with structure: section → context → divider → actions

2. **And** each result is labeled as: Existing solution, Partial overlap, or No known solution

3. **And** each initiative has a "View AIPO-XXX" link button

4. **And** KB pages have descriptive links

5. **And** layout is compact per UX (Discovery flow)

6. **And** reuse opportunities are highlighted when applicable

## Tasks / Subtasks

- [x] Task 1: Create discovery Block Kit builder module (AC: #1, #5)
  - [x] Create `flows/blocks/discovery_result.py` or `config/block_templates.py` for reusable discovery blocks
  - [x] Implement block structure: section (summary) → context (metadata) → divider → actions (link buttons)
  - [x] Use Slack SDK Block Kit types: SectionBlock, ContextBlock, DividerBlock, ActionsBlock
  - [x] Keep layout compact per UX Design Specification (Discovery → Compact)

- [x] Task 2: Implement result categorization (existing/partial/none) (AC: #2)
  - [x] Add logic to assign label per result: Existing solution, Partial overlap, No known solution
  - [x] Use heuristic based on search rank/position if LLM not yet available: top results = existing, mid = partial, low/none = no known
  - [x] Document extensibility for future LLM-based semantic categorization per architecture
  - [x] Ensure empty results render "No known solution" section

- [x] Task 3: Build initiative blocks with View buttons (AC: #3)
  - [x] For each Jira initiative: SectionBlock with key, summary, status; ContextBlock with label; ActionsBlock with ButtonElement (type=button, url=issue_link, text="View AIPO-XXX")
  - [x] Use `slack_sdk.models.blocks.blocks` or equivalent for type safety
  - [x] Preserve initiative `url` from JiraClient.search_initiatives response

- [x] Task 4: Build KB page blocks with descriptive links (AC: #4)
  - [x] For each KB page: SectionBlock with title and excerpt; ContextBlock with "Docs" or label; link as ButtonElement or mrkdwn
  - [x] Use descriptive link text (page title) not raw URLs per UX copy guidelines
  - [x] Keep excerpt ≤200 chars per Story 2.3 pattern (EXCERPT_MAX_LEN)

- [x] Task 5: Replace text response with blocks in discovery flow (AC: all)
  - [x] Modify `flows/discovery.py`: replace `_format_results_as_text` usage with new block builder
  - [x] Call `client.chat_postMessage(..., blocks=blocks, text=fallback_text)` — `text` required as fallback for notifications
  - [x] Preserve audit logging, error handling, and Confluence graceful degradation from Story 2.3
  - [x] Add reuse-opportunities highlight when multiple initiatives match (AC #6)

- [x] Task 6: Add tests (AC: all)
  - [x] Test block builder: verify section→context→divider→actions structure
  - [x] Test labeling logic for empty, single, multiple results
  - [x] Test discovery flow posts blocks (not plain text)
  - [x] Mock chat_postMessage; assert blocks contain expected structure and "View AIPO-X" buttons
  - [x] Run pytest; all existing tests pass
  - [x] Run ruff check and format

## Dev Notes

### Developer Context

**Epic 2 objective:** Users can ask questions in natural language and receive structured answers with links (existing/partial/none). Stories 2.1–2.3 built entry points, Jira search, and Confluence search. This story completes the Discovery flow by replacing plain-text output with Block Kit formatted responses.

**Story placement:** Fourth and final Discovery story. Stories 2.2 and 2.3 return combined Jira + KB results as text. This story transforms that data into Block Kit blocks with labels and buttons.

**FRs covered:** FR2 (return initiatives with summaries, links), FR3 (rank by relevance; categorize existing/partial/none).

**Critical constraint:** Do NOT change Jira or Confluence search logic. Only change how results are formatted and posted. The flow continues to call `search_jira_initiatives` and `search_confluence_kb` as-is.

**Critical constraint — Block structure:** UX Design specifies: section → context → divider → actions. Architecture specifies Block Kit; Block templates: `discovery_result`. Copy guidelines: short headings (≤60 chars), plain language, descriptive link text.

### Project Structure Notes

**Target changes (from architecture.md and Story 2.2/2.3 patterns):**

```
sidekick-slack-bot/
├── flows/
│   ├── discovery.py                    # MODIFY: replace text formatting with Block Kit
│   └── blocks/                         # NEW: Block Kit builders (or config/block_templates.py)
│       ├── __init__.py
│       └── discovery_result.py          # NEW: build discovery blocks
├── tests/
│   └── flows/
│       └── test_discovery_flow.py       # MODIFY: assert blocks, not text
    └── flows/blocks/
        └── test_discovery_result.py    # NEW: block builder tests
```

**Alignment with architecture.md:** Architecture specifies `flows/discovery.py` orchestration and Block templates (`discovery_result`). Structure can live in `flows/blocks/` or `config/` — choose based on reuse (Epic 3/4 will add `ticket_confirmation`, `approval_notification`, `rejection_notification`). Recommend `flows/blocks/` or `config/` for shared block builders.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Block Kit structure** | section → context → divider → actions per UX Design Specification |
| **Slack SDK** | Use `slack_sdk.models.blocks` or raw dicts; `chat_postMessage` accepts `blocks` + `text` (text = notification fallback) |
| **SectionBlock** | Summary, key, status; mrkdwn for formatting |
| **ContextBlock** | Label: "Existing solution" / "Partial overlap" / "No known solution" |
| **DividerBlock** | Between result groups |
| **ActionsBlock** | ButtonElement with `type: "button"`, `url: <jira_link>`, `text: "View AIPO-XXX"` |
| **Max blocks** | 50 per message (Slack limit); batch or truncate if >~15 results |
| **Fallback text** | `chat_postMessage` requires `text` for notification preview; use short summary |
| **Reuse highlight** | When 2+ initiatives match, add context block: "Reuse opportunity: consider X and Y" |
| **Categorization** | Heuristic: top 1–3 = existing, 4–6 = partial, 7+ or low relevance = no known; or defer to future LLM |

### Architecture Compliance

- **Block templates:** Architecture specifies `discovery_result`, `ticket_confirmation`, etc. Create reusable builder for discovery. [Source: architecture.md#Requirements to Structure Mapping]
- **Dynamic retrieval:** No vector store; results from Jira + Confluence APIs. Categorization via heuristic (or future LLM). [Source: architecture.md#Data Architecture]
- **Listener → flow → tool:** Flow calls tools (unchanged); only output formatting changes. [Source: architecture.md#Component Boundaries]
- **Ack within 3s:** Already in Story 2.1; discovery runs async; no change. [Source: architecture.md#Communication Patterns]
- **Structured logging:** Preserve audit_log in flow. [Source: architecture.md#Format Patterns]

### Library/Framework Requirements

- **slack_sdk** — Already in requirements.txt. Use `slack_sdk.models.blocks.blocks` (SectionBlock, ContextBlock, DividerBlock, ActionsBlock) and `slack_sdk.models.blocks.block_elements` (ButtonElement).
- **chat_postMessage** — Pass `blocks=` (list of block dicts) and `text=` (plain string fallback). See [Slack API chat.postMessage](https://api.slack.com/methods/chat.postMessage).
- **Do NOT add:** New dependencies. Block Kit is built-in to Slack SDK.

### File Structure Requirements

- **Create:** `flows/blocks/discovery_result.py` (or `config/block_templates.py`), `tests/flows/blocks/test_discovery_result.py`
- **Modify:** `flows/discovery.py`, `tests/flows/test_discovery_flow.py`
- **Do NOT create:** New listeners, new tools, AgentCore/LLM integration (unless explicitly scoped)
- **Do NOT modify:** `tools/jira/`, `tools/confluence/`, `listeners/`

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass + new tests.
- **Test block builder:**
  - Empty initiatives + empty KB → "No known solution" block
  - Single initiative → section + context + actions with "View AIPO-X"
  - Multiple initiatives → correct label assignment
  - KB pages → descriptive links
  - Verify block order: section → context → divider → actions
- **Test flows/discovery.py:**
  - Mock Jira + Confluence; assert `chat_postMessage` called with `blocks` (not only `text`)
  - Assert blocks contain ButtonElement with "View AIPO-" prefix
  - Assert fallback `text` is provided
  - Confluence error → Jira-only blocks still posted
- Run ruff check and format.

### Previous Story Intelligence

**From Story 2.3 (Confluence KB Search Integration) — DONE:**

- `flows/discovery.py` calls `search_jira_initiatives` and `search_confluence_kb`, combines results via `_format_results_as_text`. **Replace** `_format_results_as_text` with block builder; keep search calls and error handling.
- Jira results: list of dicts with `key`, `summary`, `status`, `url`.
- KB results: list of dicts with `title`, `url`, `excerpt`.
- `EXCERPT_MAX_LEN = 200` for excerpts.
- Graceful degradation: if Confluence fails, post Jira-only results.
- `client.chat_postMessage(channel=..., thread_ts=..., text=...)` — change to `blocks=` and add `text=` fallback.
- Tests: 99 tests pass. Update `test_discovery_flow.py` to assert `blocks` in `chat_postMessage` call.
- **Critical:** Story 2.3 explicitly deferred Block Kit to Story 2.4. This is that story.

**From Story 2.2 (Jira Initiatives Search Integration):**

- `search_jira_initiatives` returns `[{"key": "AIPO-1", "summary": "...", "status": "...", "url": "https://..."}]`.
- Flow posts to `channel_id`, `thread_ts`. Same signature for `run_discovery`.

### Latest Tech Information

**Slack Block Kit — Python SDK:**

- **Blocks:** `SectionBlock`, `ContextBlock`, `DividerBlock`, `ActionsBlock` from `slack_sdk.models.blocks`.
- **Elements:** `ButtonElement` with `url` for link buttons (opens in browser). Use `action_id` only for interactive handlers; link buttons use `url` + `text`.
- **chat.postMessage:** `blocks` parameter accepts list of block dicts. `text` parameter required for fallback (notifications, accessibility). Max 50 blocks per message.
- **Structure:** Each block is a dict with `type`, optional `block_id`. SectionBlock has `text` (mrkdwn). ActionsBlock has `elements` (max 25). ButtonElement: `type: "button"`, `text: {"type": "plain_text", "text": "View AIPO-123"}`, `url: "https://..."`.

**Slack Block Kit Builder:** Use [Block Kit Builder](https://app.slack.com/block-kit-builder) for visual prototyping.

### Project Context Reference

- No project-context.md found. Rely on architecture.md, epics.md, PRD, UX Design Specification.

### References

- [Source: epics.md#Story 2.4 — Discovery Results and Block Kit Response]
- [Source: architecture.md#Requirements to Structure Mapping — discovery_result template]
- [Source: architecture.md#Data Architecture — dynamic retrieval]
- [Source: ux-design-specification.md#Design Direction — Discovery → Compact]
- [Source: ux-design-specification.md#Discovery & Query Flow — labels existing/partial/none]
- [Source: 2-3-confluence-kb-search-integration.md — discovery flow, result format, graceful degradation]
- [Source: Slack API — chat.postMessage, Block Kit reference]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented Block Kit discovery result builder in `flows/blocks/discovery_result.py` with section→context→divider→actions structure per AC #1.
- Result categorization: heuristic labels (top 1-3=existing, 4-6=partial, 7+=no known); extensible for future LLM per architecture.
- Initiative blocks: SectionBlock + ContextBlock + DividerBlock + ActionsBlock with LinkButtonElement ("View AIPO-XXX").
- KB blocks: SectionBlock with title/excerpt (≤200 chars), descriptive link buttons.
- Reuse opportunity context block when 2+ initiatives match (AC #6).
- Replaced `_format_results_as_text` in `flows/discovery.py` with `build_discovery_blocks`; `chat_postMessage` now uses blocks + fallback text.
- 12 new block builder tests; updated discovery flow tests for blocks. All 111 tests pass. Ruff check and format pass.
- **Code review fixes (2026-02-19):** Enforced Slack 50-block limit with truncation; added slack_send audit_log per architecture; fallback for initiatives/KB without URL ("link unavailable"); strengthened test_labeling_multiple_results; updated run_discovery docstring. All 113 tests pass.

### File List

- sidekick-slack-bot/flows/blocks/__init__.py (NEW)
- sidekick-slack-bot/flows/blocks/discovery_result.py (NEW)
- sidekick-slack-bot/flows/discovery.py (MODIFIED)
- sidekick-slack-bot/tests/flows/blocks/test_discovery_result.py (NEW)
- sidekick-slack-bot/tests/flows/test_discovery_flow.py (MODIFIED)

## Change Log

- 2026-02-19: Implemented Block Kit discovery results; replaced text formatting with blocks; added categorization, View buttons, KB links, reuse highlight. All ACs satisfied.
- 2026-02-19: Code review fixes: 50-block truncation, slack_send audit, URL fallback, test improvements. Status → done.
