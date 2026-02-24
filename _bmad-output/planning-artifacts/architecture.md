---
stepsCompleted: [1, 2, 3, 4, 5, 6, 7, 8]
inputDocuments: ["ai-internal-enablement-slack-bot-prd.md"]
workflowType: 'architecture'
project_name: 'sidekick'
user_name: 'ai-experience'
date: '2026-02-17'
lastStep: 8
status: 'complete'
completedAt: '2026-02-17'
---

# Architecture Decision Document

_This document builds collaboratively through step-by-step discovery. Sections are appended as we work through each architectural decision together._

## Project Context Analysis

### Requirements Overview

**Functional Requirements:**
- **Discovery & Query Flow:** Natural language parsing, semantic search across Jira initiatives and Confluence KB. Results ranked by relevance with clear categorization (existing solution / partial overlap / no known solution). Must highlight reuse opportunities. Discovery flow is distinct from creation—separate APIs and behavior.
- **New Initiative Request Flow:** Free-text input with optional guided prompts. NLP/NLU extraction of structured data into 9+ Jira fields (summary, problem statement, description, tech stack labels, cross-team impact, tool type, owning team, reporter, labels). Creates Jira ticket and surfaces related initiatives and KB pages. Deduplication flagging. Multi-turn flow with progressive disclosure—model session/thread state explicitly (Slack threads, Cursor chat identifiers).
- **Approval, Rejection & Status Flow:** Event-driven Slack notifications when Jira initiative status changes. Approval messages include standards, blueprints, KB references, related initiatives. Rejection messages include rationale and suggested alternatives.
- **Initiative Linking:** Automatic link maintenance between related initiatives. Surfaces related initiatives to requesters and reviewers. Duplication risk highlighted. Consider lightweight feedback (thumbs up/down, "not relevant") for user correction of auto-linking.

**Non-Functional Requirements:**
- Semantic search (not keyword-only); implies vector/embedding or LLM-based retrieval. Architecture must fix semantic search approach early (embeddings vs RAG vs LLM-based).
- Respect Jira and KB access permissions (row-level or equivalent). Clarify how "what user can see" is derived and where permission resolution lives (e.g., middleware layer).
- Audit logging for actions. Define audit scope: which actions (ticket creation, Slack sends, search, NL extraction) and retention.
- Conversational UX with minimal required input, progressive disclosure, friendly tone.

**Scale & Complexity:**
- Primary domain: Integration bot (Slack + Jira + Confluence + optional Cursor)
- Complexity level: Medium-high
- Estimated architectural components: Bot runtime, NLU/search service, integration adapters (Jira, Confluence, Slack, Cursor), event handler (Jira→Slack), permission/audit layer

### Technical Constraints & Dependencies

- Jira (AIPO) is system of record; bot must not replace it
- Human-in-the-loop required for approvals; no autonomous approval decisions
- Slack primary UI (interactive messages, buttons, forms)
- Cursor secondary interface—same backend, adapted UX (single request-handler API; do not build separate backends)
- KB primary folder: Confluence RDKB space. Clarify KB structure: fixed schema or flexible indexing across pages/spaces.
- Must support Jira fields: custom dropdowns, labels, user assignment
- **Green stack standards:** Treat as configurable assets (KB links, snippets in Confluence or config store), not hardcoded. Version without code changes.
- **Regulatory/compliance:** Internal-only; document explicitly for security and governance alignment.

### Cross-Cutting Concerns Identified

- **Authentication & Authorization:** User identity across Slack, Jira, Confluence; permission propagation from Jira/KB. Permission resolution layer.
- **Semantic Search Infrastructure:** Embedding model, vector store, or LLM-based retrieval. Technology decision required early.
- **Event Synchronization:** Reliable Jira→Slack delivery. Decide: webhooks vs polling. Retry and backoff strategy required.
- **Multi-Channel Abstraction:** Single backend with channel-specific presentation (Slack blocks vs Cursor UX).
- **Auditability:** Structured logging; defined scope and retention.
- **Resilience & Fallbacks:** Jira down, Confluence slow, NL extraction failure. Define retry, queue, partial response, human handoff.
- **Deduplication Logic:** Similarity scoring (embeddings or TF-IDF), threshold, human review step. Keep simple; avoid over-automation.

## Starter Template Evaluation

### Primary Technology Domain

Slack bot / integration backend—Jira, Confluence, NLU (semantic search, initiative extraction). Aligns with existing Python/strands/bedrock agent stack.

### Starter Options Considered

- **Bolt for Python** (slack-samples/bolt-python-starter-template): Aligns with existing Python/bedrock/strands stack; listener-based structure; Socket Mode for local dev.
- **Bolt for TypeScript** (slack-samples/bolt-ts-starter-template): Strong Node ecosystem for Jira/Confluence; would introduce second runtime if strands remains in Python.

### Selected Starter: Bolt for Python (slack-samples/bolt-python-starter-template)

**Rationale for Selection:** Single Python runtime; reuse of strands-agents and bedrock for NLU; consistent with existing `requirements.txt`; listener structure maps to shortcuts, views, message flows from PRD.

**Initialization Command:**

```bash
# Using Slack CLI (recommended)
slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template

# Or via git
git clone https://github.com/slack-samples/bolt-python-starter-template.git sidekick-slack-bot
cd sidekick-slack-bot
python3 -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

**Architectural Decisions Provided by Starter:**

- **Language & Runtime:** Python 3.7+
- **Slack Framework:** Bolt for Python (listeners, shortcuts, views, Socket Mode)
- **Project Structure:** `/listeners` by Slack feature (shortcuts, views, messages)
- **Linting:** Ruff
- **Testing:** pytest
- **Manifest:** `manifest.json` for app configuration

**Development Experience:** `app.py` entry point, listener routing, Socket Mode for local dev (no ngrok required for basic flows). OAuth/ngrok documented for multi-workspace distribution.

**Note:** Project initialization using this starter should be the first implementation story.

## Core Architectural Decisions

### Decision Priority Analysis

**Critical Decisions (Block Implementation):**
- Data & state: AgentCore built-in memory (no separate primary DB)
- Search: Dynamic retrieval (no vector store)
- Logging: CloudWatch

**Important Decisions (Shape Architecture):**
- Jira/Confluence auth, event handling, deployment (to be refined in implementation)

**Deferred Decisions (Post-MVP):**
- Vector store / semantic search indexing if dynamic approach insufficient

### Data Architecture

- **Session & State:** Amazon Bedrock AgentCore built-in memory. Short-term (session/thread) and long-term (user preferences, summaries) via AgentCore Memory API. No separate DynamoDB, Redis, or PostgreSQL. AgentCore handles storage dynamically by namespace (actor ID, session ID).
- **Vector Store:** None. Discovery & query done dynamically—LLM reasons over Jira/Confluence API results at request time. No pre-indexed embeddings or RAG pipeline.
- **Audit / Logs:** CloudWatch. Structured logging for ticket creation, Slack sends, search, NL extraction. No dedicated audit table; logs are source of truth for observability and compliance.

### Authentication & Security

- **Slack:** Bolt OAuth (from starter). Bot token for receiving events and posting replies. Users interact with the bot; no user-level Slack OAuth needed.
- **Jira / Confluence:** **Bot service account.** The bot is the entity interacting with Atlassian—not the user. Single Atlassian API token (or service account OAuth) with access to AIPO project and RDKB KB. All devs effectively see the same data via the bot. No per-user Atlassian auth or AgentCore Identity required.
- **Secrets:** AWS Secrets Manager or SSM Parameter Store for `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN` (Socket Mode), `ATLASSIAN_API_TOKEN` (or equivalent).

### API & Communication Patterns

- **Jira → Slack events:** Webhooks vs polling TBD. Queue (e.g. SQS) for retries recommended.
- **Integrations:** Jira REST API, Confluence REST API. AgentCore/strands tools call these on demand.

### Frontend Architecture

- N/A. Slack Blocks and Cursor UX are presentation; backend remains channel-agnostic.

### Infrastructure & Deployment

- **Runtime:** ECS Fargate (or similar) for Socket Mode. Lambda possible only if switching to HTTP with public URL.
- **Config:** SSM / Secrets Manager for tokens and config.

### Party Mode Enhancements (Validation)

**Revisit Triggers:** When to add caching or retrieval layer:
- Discovery query latency exceeds X seconds (define threshold in implementation)
- API calls per user per day exceed Y (rate limit or cost threshold)
- User feedback indicates missed or incorrect results

**Audit Scope:** Explicit list of actions to log in CloudWatch:
- Ticket create/update, Slack send, search, NL extraction, errors
- Define retention policy and Log Insights schema

**Permission Resolution:** Bot service account for Atlassian. No user→Atlassian mapping. Bot credentials grant access; all devs share the bot’s view of AIPO and KB.

**Latency Mitigation:** Short-term cache (e.g. 5-min TTL) for discovery queries if needed; progressive loading UX ("Searching…" indicators).

**AgentCore Limits:** Validate memory limits (session length, namespace size) before relying on long multi-turn initiative flows. Add persistence fallback if required.

### Decision Impact Analysis

**Implementation Sequence:**
1. Bolt + AgentCore integration (session/state via AgentCore memory)
2. Jira/Confluence adapters as tools; dynamic retrieval (no vector store)
3. CloudWatch structured logging with defined audit schema
4. Jira event → Slack flow (webhook or polling TBD)

## Implementation Patterns & Consistency Rules

_Sources: [slack-samples/bolt-python-starter-template](https://github.com/slack-samples/bolt-python-starter-template), [Slack Bolt Python docs](https://slack.dev/bolt-python), [PEP 8](https://peps.python.org/pep-0008/), [AWS Powertools Python Logger](https://docs.aws.amazon.com/powertools/python/latest/core/logger/)_

### Pattern Categories Defined

**Critical Conflict Points Identified:** Naming, project structure, logging format, listener behavior.

### Naming Patterns

**Python (PEP 8):**
- **Functions & variables:** `snake_case` (e.g. `search_initiatives`, `jira_adapter`)
- **Classes:** `CapWords` (PascalCase) (e.g. `JiraAdapter`, `ConfluenceClient`)
- **Constants:** `ALL_UPPERCASE_WITH_UNDERSCORES`
- **Modules:** `snake_case`; packages `alllowercase`

**Bolt listener structure (from starter):**
- `listeners/` subdirs by Slack feature: `actions/`, `commands/`, `events/`, `messages/`, `shortcuts/`, `views/`
- Each subdir has `register(app)`; `listeners/__init__.py` calls `register_listeners(app)`

**Tool naming (strands/AgentCore):**
- Snake_case, verb_noun: `search_jira_initiatives`, `create_jira_ticket`, `search_confluence_kb`

### Structure Patterns

**Project organization (bolt-python-starter-template):**
```
app.py              # Thin entry; SocketModeHandler
listeners/          # actions, commands, events, messages, shortcuts, views
  __init__.py       # register_listeners(app)
  {category}/       # register(app) per category
tests/              # pytest; testpaths=["tests"]
manifest.json
pyproject.toml      # ruff, pytest config
```

**Linting (starter uses Ruff):** `line-length=125`, `exclude=[".venv","venv"]`, `quote-style="double"`

### Format Patterns

**CloudWatch structured logging (AWS Powertools / best practices):**
- JSON per log line. Standard keys: `level`, `location`, `message`, `timestamp`, `service`
- Audit extension: `action` (ticket_create|slack_send|search|nl_extraction|error), `actor_id`, `resource_id`, `status`
- Timestamp: ISO 8601 or Powertools default
- Ref: [AWS Lambda Python logging](https://docs.aws.amazon.com/lambda/latest/dg/python-logging.html), [Serverless logging](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/opex-logging.html)

### Communication Patterns

**Bolt listener rules:**
- **Ack within 3 seconds** – call `ack()` first in handlers ([Slack lazy listeners](https://docs.slack.dev/tools/bolt-python/concepts/lazy-listeners))
- For long work: use lazy listeners (`process_before_response=True`) or ack immediately then process async
- Slack `thread_ts` = session ID for multi-turn flows

### Process Patterns

**Error handling:** Try/except at listener boundaries; log full traceback; respond to user with fallback message. Never leave user without a response.

**Logging:** Use AWS Powertools Logger or structlog; structured JSON for CloudWatch Logs Insights.

### Enforcement Guidelines

**All AI agents MUST:**
- Follow PEP 8 (snake_case, CapWords for classes)
- Use Bolt starter structure (`listeners/{category}/`, `register_listeners`)
- Call `ack()` within 3 seconds in listeners
- Emit structured JSON logs with audit keys for actions
- Pass Ruff (or equivalent) before merge

**References:**
- Bolt starter: https://github.com/slack-samples/bolt-python-starter-template
- PEP 8: https://peps.python.org/pep-0008/
- AWS Powertools Logger: https://docs.aws.amazon.com/powertools/python/latest/core/logger/

## Project Structure & Boundaries

### Complete Project Directory Structure

```
sidekick/
├── README.md
├── requirements.txt
├── pyproject.toml
├── manifest.json
├── .env.example
├── .gitignore
├── app.py
├── app_oauth.py                    # OAuth for multi-workspace (optional)
├── config/
│   ├── __init__.py
│   ├── green_stack.py              # Green stack standards (KB links, snippets)
│   └── settings.py                 # Env, SSM, Secrets Manager
├── listeners/
│   ├── __init__.py                 # register_listeners(app)
│   ├── actions/                    # Button/form submissions
│   │   ├── __init__.py
│   │   ├── register.py
│   │   └── initiative_actions.py   # New Initiative flow actions
│   ├── commands/                   # Slash commands
│   │   ├── __init__.py
│   │   ├── register.py
│   │   └── discovery.py            # /discover or similar
│   ├── events/                     # Slack events
│   │   ├── __init__.py
│   │   ├── register.py
│   │   └── app_mention.py          # @bot mentions (discovery queries)
│   ├── messages/                   # Message handlers
│   │   ├── __init__.py
│   │   ├── register.py
│   │   └── discovery_query.py      # Discovery & Query flow
│   ├── shortcuts/                  # Global/message shortcuts
│   │   ├── __init__.py
│   │   ├── register.py
│   │   ├── new_initiative.py       # New Initiative Request flow
│   │   └── discovery.py
│   └── views/                      # Modal submissions
│       ├── __init__.py
│       ├── register.py
│       └── initiative_form.py      # New Initiative modal submit
├── tools/                          # strands/AgentCore tools (Jira, Confluence)
│   ├── __init__.py
│   ├── jira/
│   │   ├── __init__.py
│   │   ├── client.py               # Jira REST client
│   │   ├── search_initiatives.py   # search_jira_initiatives tool
│   │   ├── create_ticket.py        # create_jira_ticket tool
│   │   └── webhook_handler.py      # Jira → Slack (TBD)
│   ├── confluence/
│   │   ├── __init__.py
│   │   ├── client.py               # Confluence REST client
│   │   └── search_kb.py            # search_confluence_kb tool
│   └── agentcore/
│       ├── __init__.py
│       └── memory.py               # AgentCore memory wrapper
├── flows/                          # Flow orchestration (optional layer)
│   ├── __init__.py
│   ├── discovery.py                # Discovery & Query orchestration
│   ├── new_initiative.py           # New Initiative Request orchestration
│   └── status_notify.py            # Approval/Rejection Slack notify
├── tests/
│   ├── __init__.py
│   ├── conftest.py                 # pytest fixtures
│   ├── listeners/
│   │   ├── test_discovery.py
│   │   └── test_new_initiative.py
│   └── tools/
│       ├── test_jira_client.py
│       └── test_confluence_client.py
├── logs/                           # pytest log output (pyproject)
└── .github/
    └── workflows/
        └── ci.yml
```

### Architectural Boundaries

**API Boundaries:**
- **External:** Jira REST API (AIPO), Confluence REST API (RDKB), Slack API. All via tools/ adapters.
- **Internal:** Listeners receive Slack events; tools called by strands/AgentCore. No public HTTP API unless Cursor interface added.
- **Auth:** Bolt bot token (Slack); Atlassian API token in SSM/Secrets Manager (bot service account; bot interacts with Jira/Confluence, not the user).

**Component Boundaries:**
- **listeners/** — Slack platform layer; ack within 3s; delegate to tools/flows.
- **tools/** — Jira/Confluence/AgentCore integrations; stateless; used by strands.
- **config/** — Green stack, env, secrets; no business logic.
- **flows/** — Optional orchestration across tools; multi-turn logic.

**Data Boundaries:**
- No DB. AgentCore memory for session/state. CloudWatch for audit logs. Jira/Confluence are source of truth.

### Requirements to Structure Mapping

**Discovery & Query Flow:**
- `listeners/messages/discovery_query.py`, `listeners/commands/discovery.py`, `listeners/events/app_mention.py`
- `tools/jira/search_initiatives.py`, `tools/confluence/search_kb.py`
- `flows/discovery.py` (orchestration)

**New Initiative Request Flow:**
- `listeners/shortcuts/new_initiative.py`, `listeners/views/initiative_form.py`, `listeners/actions/initiative_actions.py`
- `tools/jira/create_ticket.py`, `tools/confluence/search_kb.py` (for related KB)
- `flows/new_initiative.py`

**Approval, Rejection & Status Flow:**
- `tools/jira/webhook_handler.py` (Jira → SQS → Lambda or ECS task)
- `flows/status_notify.py` (Slack message formatting)

**Cross-Cutting:**
- `config/green_stack.py` — Green stack links for approval messages
- `tools/agentcore/memory.py` — Session state
- Structured logging in all listeners/tools

### Integration Points

**Internal:** Listeners → flows (optional) → tools. Tools are strands-callable.

**External:** Jira REST, Confluence REST, Slack API, AgentCore Memory API.

**Data Flow:** User (Slack) → Listener → strands/LLM + tools (Jira/Confluence/AgentCore) → Response (Slack).

## Architecture Validation Results

### Coherence Validation ✅

**Decision Compatibility:** Bolt Python + AgentCore + strands + Jira/Confluence integrate. No vector store aligns with dynamic retrieval. CloudWatch for logs; AgentCore for state. No conflicting tech choices.

**Pattern Consistency:** PEP 8, Bolt starter structure, ack-within-3s, structured logging—all aligned with stack. Naming and structure patterns support the decisions.

**Structure Alignment:** `listeners/`, `tools/`, `config/`, `flows/` map to PRD flows. Boundaries clear. Integration points defined.

### Requirements Coverage Validation ✅

**Functional Requirements Coverage:**
- Discovery & Query: `listeners/messages`, `commands`, `events` + `tools/jira`, `tools/confluence` + `flows/discovery`
- New Initiative Request: `listeners/shortcuts`, `views`, `actions` + `tools/jira/create_ticket` + `flows/new_initiative`
- Approval/Status: `tools/jira/webhook_handler` + `flows/status_notify`
- Initiative Linking: handled in tools/flows (dynamic retrieval, dedup logic)

**Non-Functional Requirements:** AgentCore memory (session/state), CloudWatch (audit), bot service account for Atlassian (decided), structured logging.

### Implementation Readiness Validation ✅

**Decision Completeness:** Critical decisions documented. Versions via starter. Auth decided (bot service account); webhooks vs polling TBD.

**Structure Completeness:** Full tree defined. Listeners, tools, config, flows, tests. Integration points and boundaries documented.

**Pattern Completeness:** Naming, structure, logging, ack rules, error handling. Sources cited.

### Gap Analysis Results

**Important Gaps (non-blocking):**
- Jira webhook vs polling—decide in implementation (auth decided: bot service account)
- Cursor interface: structure supports single backend; Cursor adapter not yet specified
- strands integration: tools are callable; exact wiring to Bolt listeners TBD

**Nice-to-Have:** Example `register.py` for each listener category; conftest fixtures for tests.

### Architecture Completeness Checklist

**✅ Requirements Analysis:** Project context, scale, constraints, cross-cutting concerns mapped.

**✅ Architectural Decisions:** AgentCore, no vector store, CloudWatch, Bolt Python, starter choice.

**✅ Implementation Patterns:** PEP 8, Bolt structure, ack rules, logging, Ruff.

**✅ Project Structure:** Full tree, boundaries, requirements mapping.

### Architecture Readiness Assessment

**Overall Status:** READY FOR IMPLEMENTATION

**Confidence Level:** High—decisions coherent, requirements covered, structure specific. TBD items are implementation-phase choices.

**Key Strengths:** Clear stack (Bolt + AgentCore + strands), lean (no DB, no vector store), patterns from authoritative sources, PRD flows mapped to structure.

**Areas for Future Enhancement:** Cursor adapter, caching layer if latency triggers hit, vector store if dynamic retrieval insufficient.

### Implementation Handoff

**AI Agent Guidelines:**
- Follow architectural decisions as documented
- Use implementation patterns consistently
- Respect project structure and boundaries
- Refer to this document for architectural questions

**First Implementation Priority:**
```bash
slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template
# Then integrate AgentCore, add tools/, config/, map listeners to PRD flows.
```
