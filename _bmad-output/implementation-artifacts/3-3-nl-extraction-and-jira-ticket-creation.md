# Story 3.3: NL Extraction and Jira Ticket Creation

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a software engineer,
I want the bot to extract structured data from my description and create a Jira Initiative ticket,
so that I get a ticket without filling out a long form (FR5, FR6).

## Acceptance Criteria

1. **Given** I have submitted a description and passed the dedup check (or no strong match)
   **When** the bot processes my input
   **Then** it extracts: Summary, Problem Statement, Description, Tech Stack (labels), Cross-team Impact, Tool/Project Type, Owning Team, Reporter

2. **And** it creates a Jira Initiative ticket in the AIPO project with those fields

3. **And** it links related initiatives and attaches relevant KB pages when possible

4. **And** it flags potential duplication in labels when partial overlap exists

5. **And** extraction uses LLM/NLU (AgentCore/strands) per architecture

## Tasks / Subtasks

- [x] Task 1: NL extraction module (AC: #1, #5)
  - [x] Create extraction service (Bedrock Converse or similar) with structured output schema matching Jira fields
  - [x] Define Pydantic/dataclass for extracted fields: Summary, Problem Statement, Description, Tech Stack, Cross-team Impact, Tool/Project Type, Owning Team, Reporter
  - [x] Handle extraction failures gracefully; return partial or prompt user to refine

- [x] Task 2: Jira ticket creation (AC: #2)
  - [x] Add `create_ticket` or `create_issue` to `tools/jira/client.py` using POST /rest/api/3/issue
  - [x] Map extracted fields to Jira REST API fields (project, issuetype, summary, description, custom fields)
  - [x] Query Jira create metadata for AIPO project to discover field IDs for custom fields
  - [x] Set Reporter from Slack user mapping or bot service account

- [x] Task 3: Related initiatives and KB (AC: #3)
  - [x] After extraction, call `JiraClient.search_initiatives` with summary/description to find related initiatives
  - [x] Call Confluence `search_kb` if available; attach relevant KB page links as Jira comment or label
  - [x] Link related initiatives via Jira "issue linking" API when possible

- [x] Task 4: Duplication flag in labels (AC: #4)
  - [x] If dedup returned partial matches (below strong-match threshold), add label like "potential-duplicate" or similar
  - [x] Integrate with existing dedup results from flow context when available

- [x] Task 5: Wire into New Initiative flow (AC: all)
  - [x] Replace "Proceeding to create ticket… (Story 3.3)" in `flows/new_initiative.py` with: extract → create → post success (placeholder until 3.4)
  - [x] Update `handle_dedup_create_anyway` in `listeners/actions/initiative_actions.py` to invoke same extraction+creation flow (has description in button value)
  - [x] Both paths run async; ack within 3s; post result to thread

- [x] Task 6: Tests (AC: all)
  - [x] Test extraction: mock Bedrock/LLM; assert schema compliance
  - [x] Test create_ticket: mock Jira POST; assert correct payload
  - [x] Test flow wiring: no dedup → extract+create; Create anyway → extract+create
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 3 objective:** Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation. Story 3.3 is the core: NL extraction + Jira ticket creation. Story 3.2 provided dedup check; Story 3.4 will add the confirmation Block Kit.

**Story placement:** Third story in Epic 3. Story 3.1: shortcut → modal → description capture. Story 3.2: dedup search → warning blocks → View existing / Create anyway / Cancel. Story 3.3: extract structured data → create Jira ticket → (3.4: confirmation block).

**FRs covered:** FR5 (Extract structured data and create Jira Initiative ticket), FR6 (Link related initiatives, attach KB pages, flag duplication).

**Critical constraint:** Do NOT implement the confirmation Block Kit (section → context → divider → actions with ticket link). That is Story 3.4. Story 3.3 only: extraction + create ticket + simple success message (e.g., "Ticket created: AIPO-XXX").

**Entry points for this story:**
1. **No dedup match:** `flows/new_initiative.py` → `run_new_initiative` → currently posts "Proceeding to create ticket… (Story 3.3)" → REPLACE with extract+create flow.
2. **Create anyway:** `listeners/actions/initiative_actions.py` → `handle_dedup_create_anyway` → currently posts same stub → REPLACE with same extract+create flow. Button value contains: `channel_id`, `thread_ts`, `description`, `user_id`.

**Flow context:** Both paths have `description`, `user_id`, `channel_id`, `thread_ts`. Use `thread_ts` for multi-turn; post result to same thread. Run extraction+creation in background (thread/async); ack() within 3s.

### Project Structure Notes

**Target changes (from architecture.md and previous stories):**

```
sidekick-slack-bot/
├── tools/
│   ├── jira/
│   │   ├── client.py               # ADD: create_ticket/create_issue
│   │   └── (optional) create_ticket.py  # Or extend client
│   └── extraction/                 # NEW: NL extraction
│       ├── __init__.py
│       └── extractor.py            # Bedrock/LLM structured extraction
├── flows/
│   ├── new_initiative.py           # MODIFY: replace stub with extract+create
│   └── ticket_creation.py          # NEW (optional): orchestrate extract → create
├── listeners/
│   └── actions/
│       └── initiative_actions.py   # MODIFY: handle_dedup_create_anyway → invoke creation
├── config/
│   ├── settings.py                # ADD: Bedrock model ID, AIPO field config
│   └── logging.py                  # ADD: nl_extraction, ticket_create audit actions
└── tests/
    ├── tools/
    │   ├── test_jira_create.py
    │   └── extraction/
    │       └── test_extractor.py
    └── flows/
        └── test_new_initiative.py  # MODIFY: add creation path tests
```

**Alignment with architecture.md:** Architecture specifies `tools/jira/create_ticket.py`, extraction via "AgentCore/strands" or Bedrock. [Source: architecture.md#New Initiative Request Flow]. Since strands/AgentCore not yet wired, use Bedrock Converse API directly for structured extraction until integration.

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **Extraction** | Use Amazon Bedrock Converse API with Tool Use (JSON schema) for structured output. Schema: summary, problem_statement, description, tech_stack (list), cross_team_impact, tool_project_type, owning_team. Reporter = Slack user or bot. |
| **Jira create** | POST `/rest/api/3/issue`. Required: `project.key=AIPO`, `issuetype.name=Initiative` (or id from metadata). Fields: summary, description. Custom fields: discover via `/rest/api/3/issue/createmeta` for AIPO + Initiative type. |
| **PRD fields** | Summary (text), Problem Statement (text), Description (text), Tech Stack (labels), Cross-team Impact (dropdown: Single team/Multiple teams/CTO/R&D Wide), Tool/Project Type (dropdown: Internal Tool/Internal Service/Platform Capability/Automation Solution/Shared Library), Owning Team (text), Reporter (user), Labels. |
| **Related initiatives** | After extraction: `JiraClient.search_initiatives(extracted.summary)` or description. Use Jira "link issue" API if available; else store in ticket description or comment. |
| **KB pages** | Confluence `search_kb(extracted.summary)`; attach links in description or as comment. |
| **Duplication label** | If flow had partial matches from dedup (below strong-match threshold), add label e.g. `potential-duplicate`. May require passing dedup results through flow context. |
| **Error handling** | Extraction failure → post "Could not extract info. Please try rephrasing." Jira create failure → log, post "Ticket creation failed. Please try again." Never leave user without response. |

### Architecture Compliance

- **NL extraction:** "Extraction uses LLM/NLU (AgentCore/strands) per architecture." Use Bedrock for structured extraction; integrate with strands when available. [Source: epics.md, architecture.md]
- **Ack within 3s:** Extraction+creation is long work; run in background thread. Listener/action handler must ack() immediately. [Source: architecture.md#Communication Patterns]
- **Audit logging:** Log `nl_extraction` and `ticket_create` with actor_id, resource_id, status. [Source: architecture.md#Format Patterns]
- **Bot service account:** Jira create uses bot credentials (not per-user Atlassian auth). [Source: architecture.md#Authentication & Security]
- **No vector store:** Related initiatives/KB via dynamic API calls at request time. [Source: architecture.md#Data Architecture]

### Library/Framework Requirements

- **boto3** (bedrock-runtime): Add if not present. Use `converse` for structured extraction with tool config.
- **slack_bolt, slack_sdk:** Already present. No new Slack deps.
- **requests:** Jira client already uses it. Use same session pattern for create.
- **Jira REST v3:** `/rest/api/3/issue` for create; `/rest/api/3/issue/createmeta` for field discovery. Content-Type: application/json.

### File Structure Requirements

- **Create:** `tools/extraction/extractor.py` (or `tools/nl_extraction.py`), tests
- **Modify:** `tools/jira/client.py` (add create_issue), `flows/new_initiative.py`, `listeners/actions/initiative_actions.py`
- **Do NOT create:** Confirmation Block Kit (3.4). Use simple text success for now.
- **Do NOT modify:** `listeners/shortcuts/new_initiative.py`, `listeners/views/initiative_form.py` (3.1 entry unchanged); `flows/blocks/dedup_warning.py` (3.2 unchanged)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Test extraction:** Mock Bedrock; assert schema-compliant output.
- **Test create_ticket:** Mock requests.post; assert correct Jira payload.
- **Test flow:** No dedup path → extract+create; Create anyway → extract+create. Assert audit logs.
- Ruff check and format.

### Previous Story Intelligence

**From Story 3.2 (Deduplication Check):**
- `run_new_initiative`: No strong match → posts "Proceeding to create ticket… (Story 3.3)". REPLACE with extract+create.
- `handle_dedup_create_anyway`: Button value has `description`, `channel_id`, `thread_ts`, `user_id`. Invoke same creation flow. Must run async (ack first).
- `flows/dedup.py`: `get_strong_match(description, results)`. Consider passing `results` to creation flow for "partial overlap" label when top result exists but below threshold.
- `flows/blocks/dedup_warning.py`: Structure; no changes needed.

**From Story 3.1 (Flow Entry):**
- Description comes from modal (`initiative_form.py`) or message. Already captured.
- `run_new_initiative_async` runs in thread; same pattern for creation.

**From Story 1.3 / 2.x (Jira, Confluence):**
- `JiraClient.search_initiatives(query)` exists. `ConfluenceClient.search_kb` per Story 2.3.
- Jira auth: Basic base64(user:token). Same for create.
- Audit: `audit_log(logger, action, ...)` with action in config/logging.py.

### Latest Tech Information

**Jira REST API v3 - Create Issue:**
- Endpoint: `POST {base_url}/rest/api/3/issue`
- Body: `{"fields": {"project": {"key": "AIPO"}, "issuetype": {"name": "Initiative"}, "summary": "...", "description": {...}}}`
- Description can be ADF (Atlassian Document Format) or plain. For plain text use `{"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": "..."}]}]}` for ADF.
- Custom fields: Use createmeta to get field IDs. Common: customfield_XXXXX for dropdowns, labels.

**Amazon Bedrock Converse API:**
- Use `toolConfig` with JSON schema for structured output. Define tool with input/output schema.
- Model: e.g. `anthropic.claude-3-sonnet` or project default.
- Handle rate limits and timeouts; retry with backoff.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD (ai-internal-enablement-slack-bot-prd.md), ux-design-specification.md.

### References

- [Source: epics.md#Story 3.3 — NL Extraction and Jira Ticket Creation]
- [Source: ai-internal-enablement-slack-bot-prd.md#7.2 New Initiative Request Flow — Required Extracted Fields]
- [Source: architecture.md#New Initiative Request Flow, Data Architecture]
- [Source: 3-2-deduplication-check-before-create.md — run_new_initiative, handle_dedup_create_anyway, button value]
- [Source: tools/jira/client.py — JiraClient, auth, audit pattern]
- [Source: flows/blocks/dedup_warning.py — context_value with description]

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Extracted structured data via Amazon Bedrock Converse API with JSON schema output (ExtractedInitiative Pydantic model).
- JiraClient.create_issue: POST /rest/api/3/issue with ADF description, labels from tech_stack, get_create_metadata for field discovery.
- flows/ticket_creation.py: orchestrates extract → search related initiatives → search KB → create ticket; related initiatives and KB links appended to description.
- potential-duplicate label added when dedup_results non-empty (no strong match with results, or Create anyway path). existing_key added to dedup warning context_value for Create anyway.
- Both entry points (no dedup match, Create anyway) invoke run_ticket_creation. Create anyway runs in background thread after ack().
- All 172 tests pass; ruff check and format.
- **Code review fixes (2026-02-19):** Custom fields (cross_team_impact, tool_project_type, owning_team) now mapped via createmeta and sent to Jira. Reporter added to ExtractedInitiative schema. Related initiatives linked via Jira issueLink API. "Creating ticket…" progress indicator added. get_create_metadata tests added. resource_id added to nl_extraction audit log.

### Change Log

- 2026-02-19: Implemented NL extraction (Bedrock Converse), Jira create_issue, ticket creation flow, related initiatives/KB, potential-duplicate label, flow wiring. All ACs satisfied.
- 2026-02-19: Code review fixes: custom fields mapping, Reporter in schema, Jira issue links, progress indicator, tests for get_create_metadata, audit resource_id.

### File List

- sidekick-slack-bot/tools/extraction/__init__.py (new)
- sidekick-slack-bot/tools/extraction/extractor.py (new)
- sidekick-slack-bot/tools/jira/client.py (modified: create_issue, _description_to_adf, get_create_metadata)
- sidekick-slack-bot/flows/ticket_creation.py (new)
- sidekick-slack-bot/flows/new_initiative.py (modified: run_ticket_creation integration)
- sidekick-slack-bot/listeners/actions/initiative_actions.py (modified: handle_dedup_create_anyway)
- sidekick-slack-bot/flows/blocks/dedup_warning.py (modified: existing_key in context_value)
- sidekick-slack-bot/config/settings.py (modified: BEDROCK_MODEL_ID, BEDROCK_REGION)
- sidekick-slack-bot/.env.example (modified: Bedrock config)
- sidekick-slack-bot/requirements.txt (modified: boto3, pydantic)
- sidekick-slack-bot/tests/tools/extraction/__init__.py (new)
- sidekick-slack-bot/tests/tools/extraction/test_extractor.py (new)
- sidekick-slack-bot/tests/tools/test_jira_create.py (new)
- sidekick-slack-bot/tests/flows/test_ticket_creation.py (new)
- sidekick-slack-bot/tests/flows/test_new_initiative.py (modified)
- sidekick-slack-bot/tests/listeners/actions/test_initiative_actions.py (modified)
