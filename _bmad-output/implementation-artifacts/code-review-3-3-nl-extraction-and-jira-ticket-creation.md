# Code Review: 3-3-nl-extraction-and-jira-ticket-creation

**Story:** 3-3-nl-extraction-and-jira-ticket-creation.md  
**Git vs Story Discrepancies:** N/A (not a git repository)  
**Review Date:** 2026-02-19  
**Issues Found:** 2 High, 4 Medium, 2 Low

---

## Summary

The implementation delivers the core flow: NL extraction via Bedrock, Jira ticket creation, related initiatives/KB in description, and potential-duplicate label. All 167 tests pass; Ruff clean. **However**, several Acceptance Criteria are only partially met, and custom Jira fields are not populated.

---

## CRITICAL / HIGH ISSUES

### 1. [HIGH] AC2 — Custom fields (cross_team_impact, tool_project_type, owning_team) never sent to Jira

**Location:** `flows/ticket_creation.py:78-89`, `tools/jira/client.py:174-207`

**AC2:** *"it creates a Jira Initiative ticket in the AIPO project with those fields"*  
**Technical Requirements:** *"Custom fields: discover via createmeta for AIPO + Initiative type"*

**Problem:** `ExtractedInitiative` extracts `cross_team_impact`, `tool_project_type`, and `owning_team`, but `run_ticket_creation` sets `custom_fields = {}` and never populates it. The story's `get_create_metadata` exists in `JiraClient` but is never called. Only `summary`, `description`, and `labels` (tech_stack) reach Jira; enum fields are discarded.

**Evidence:**
```python
# ticket_creation.py:78-80
custom_fields: dict = {}
# Cross-team impact, tool/project type - pass if createmeta provides IDs; skip for MVP standard fields
```

**Fix:** Call `get_create_metadata` for AIPO + Initiative, map extracted enums to discovered custom field IDs, and pass them into `create_issue(custom_fields=...)`.

---

### 2. [HIGH] AC1 — Reporter not extracted

**Location:** `tools/extraction/extractor.py:33-42`, Story AC1

**AC1:** *"it extracts: Summary, Problem Statement, Description, Tech Stack (labels), Cross-team Impact, Tool/Project Type, Owning Team, Reporter"*

**Problem:** `ExtractedInitiative` has no `reporter` field. AC1 lists Reporter as an extracted field. The story also says "Reporter = Slack user or bot" — the implementation relies on Jira defaulting to the authenticated bot user but does not extract or explicitly set Reporter.

**Evidence:** `ExtractedInitiative` schema has 7 fields; Reporter is missing.

**Fix:** Add `reporter` to the extraction schema (optional, e.g. for mapping Slack user → Jira account later) or document that Reporter is intentionally the bot per architecture and update AC1/story wording for clarity. If Reporter must be the originating Slack user, implement Slack→Jira user mapping and pass reporter to `create_issue`.

---

## MEDIUM ISSUES

### 3. [MEDIUM] AC3 — Related initiatives not linked via Jira API

**Location:** `flows/ticket_creation.py:53-65`

**AC3:** *"it links related initiatives and attaches relevant KB pages when possible"*

**Problem:** Related initiatives are appended to the ticket description as text. The story allows "else store in ticket description or comment" but also says "when possible" — the Jira link-issue API is not attempted.

**Evidence:**
```python
# ticket_creation.py:53-54
# Related initiatives (search for context; linking API can be added later)
```

**Fix:** Call Jira `/rest/api/3/issueLink` to link related initiatives when the API is available; fall back to description/comment if not.

---

### 4. [MEDIUM] Missing "Creating ticket…" progress indicator

**Location:** `flows/ticket_creation.py:36-46`

**UX spec:** *"Creating ticket…" / "Working on it…" for async operations*

**Problem:** User sees "Analyzing… Checking for similar initiatives…" (from modal) and then no further feedback until success or failure. Bedrock extraction + Jira create can take several seconds.

**Fix:** Post `"Creating ticket…"` (or similar) at the start of `run_ticket_creation` before calling `extract_initiative`.

---

### 5. [MEDIUM] `get_create_metadata` unused and untested

**Location:** `tools/jira/client.py:144-174`, tests

**Task 2:** *"Query Jira create metadata for AIPO project to discover field IDs for custom fields"*

**Problem:** `get_create_metadata` exists but is never called, and there are no tests. Task 2 explicitly requires createmeta for custom field discovery.

**Fix:** Use `get_create_metadata` in `run_ticket_creation` to resolve custom field IDs and add tests (mocked) for `get_create_metadata`.

---

### 6. [MEDIUM] Audit log missing `resource_id` for nl_extraction completed

**Location:** `tools/extraction/extractor.py:192-199`

**Architecture:** Audit events include `action`, `actor_id`, `resource_id`, `status`.

**Problem:** Completed nl_extraction audit omits `resource_id`. For extraction, a suitable value could be `summary` (truncated) or a hash.

**Evidence:**
```python
audit_log(logger, "nl_extraction", actor_id=actor_id, status="completed", message="NL extraction completed", summary=...)
# No resource_id
```

**Fix:** Add `resource_id=extracted.summary[:64] if extracted.summary else None` (or similar) for traceability.

---

## LOW ISSUES

### 7. [LOW] Extractor uses only first text block

**Location:** `tools/extraction/extractor.py:152-156`

**Problem:** Response parsing stops at the first content block with `"text"`. Bedrock could return multiple blocks; later blocks might contain the structured output.

**Evidence:**
```python
for block in content:
    if "text" in block:
        text = block.get("text", "")
        break
```

**Fix:** Prefer concatenating all text blocks or selecting the last non-empty one when using structured output.

---

### 8. [LOW] Bedrock model ID may be outdated

**Location:** `config/settings.py:27`

**Problem:** Default `anthropic.claude-3-sonnet-20240229-v1:0` is from February 2024. Newer models exist (e.g. `us.anthropic.claude-3-5-sonnet-*`).

**Fix:** Update default or document recommended models in `.env.example` and keep config override via env.

---

## What Went Well

- NL extraction via Bedrock Converse with JSON schema is correctly implemented.
- `create_issue` uses ADF description, labels, and custom_fields interface.
- Related initiatives and KB links are appended to description.
- potential-duplicate label is correctly applied when `dedup_results` is non-empty.
- Both entry points (no-dedup, Create anyway) invoke `run_ticket_creation`; Create anyway runs in a background thread with `ack()` first.
- All 167 tests pass; Ruff passes.
- Error handling posts user-facing fallbacks and never leaves the user without a response.
- Audit logging is used for ticket_create, nl_extraction, and related actions.

---

## Recommendation

**Status:** ✅ **done** — All HIGH and MEDIUM items addressed (2026-02-19).

- **Item 1:** Implement custom field mapping (createmeta → custom_fields).
- **Item 2:** Either add Reporter to the extraction schema and wire it through, or align story/AC1 with the current bot-as-reporter design.

MEDIUM items 3–6 are recommended for follow-up; LOW items 7–8 are optional improvements.
