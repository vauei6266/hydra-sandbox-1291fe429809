---
stepsCompleted: [1, 2, 3, 4]
inputDocuments: ["ai-internal-enablement-slack-bot-prd.md", "architecture.md", "ux-design-specification.md"]
---

# sidekick - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for sidekick, decomposing the requirements from the PRD, UX Design if it exists, and Architecture requirements into implementable stories.

## Requirements Inventory

### Functional Requirements

FR1: Users can ask questions in natural language to discover initiatives, tools, and documentation; bot parses intent and searches Jira + KB.
FR2: Bot returns relevant initiatives with short summaries, Jira links, and KB links; highlights reuse opportunities.
FR3: Bot uses semantic search (not keyword-only), ranks by relevance, and categorizes results as existing solution / partial overlap / no known solution.
FR4: Users can trigger New Initiative flow; bot asks for short free-text description and optionally guides with prompts aligned to Jira fields.
FR5: Bot extracts structured data from user input and creates a Jira Initiative ticket with required fields (Summary, Problem Statement, Description, Tech Stack, Cross-team Impact, Tool/Project Type, Owning Team, Reporter, Labels).
FR6: Bot links related initiatives, attaches relevant KB pages, and flags potential duplication in labels.
FR7: Bot posts Slack confirmation with ticket link, summary of extracted info, and linked related initiatives.
FR8: When an initiative is approved, bot sends Slack message with approval, standards (Green stack), blueprint links, KB references, and related initiatives.
FR9: When an initiative is declined, bot sends Slack with reason, suggested alternatives, and links to relevant initiatives/docs.
FR10: Jira status changes are reflected in Slack with clear, human-readable explanations.
FR11: Bot maintains links between related initiatives and surfaces them to requesters and reviewers; duplication risk explicitly highlighted.
FR12: Bot checks for similar initiatives before creating a ticket; on strong match, warns user with View existing / Create anyway / Cancel options.
FR13: Bot respects Jira and KB access permissions; users see only initiatives/docs they are allowed to see.
FR14: Actions logged for auditability.

### NonFunctional Requirements

NFR1: Semantic search (not keyword-only); implies vector/embedding or LLM-based retrieval.
NFR2: Respect Jira and KB access permissions; row-level or equivalent.
NFR3: Actions logged for auditability; define audit scope and retention.
NFR4: Conversational UX with minimal input, progressive disclosure, friendly tone.
NFR5: Slack: ack within 3 seconds; use lazy listeners for long work.

### Additional Requirements

- **Starter template (Epic 1 Story 1):** Initialize project using Bolt for Python: `slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template`
- **AgentCore memory:** Session/state via AgentCore; no separate DB.
- **Dynamic retrieval:** No vector store; LLM reasons over Jira/Confluence API results at request time.
- **CloudWatch structured logging:** Audit scope: ticket create, Slack send, search, NL extraction; define retention.
- **Bot service account:** Jira/Confluence via bot credentials; no per-user Atlassian auth.
- **Project structure:** `listeners/`, `tools/`, `config/`, `flows/` per architecture.
- **Integrations:** Jira REST API, Confluence REST API.
- **Jira → Slack events:** Webhook or polling TBD; queue for retries recommended.
- **Slack Block Kit:** All responses use Block Kit; structure: section → context → divider → actions.
- **Block templates:** `discovery_result`, `ticket_confirmation`, `approval_notification`, `rejection_notification`.
- **Progress indicators:** "Searching…", "Analyzing…", "Creating ticket…" for async operations.
- **Copy guidelines:** Short headings (≤60 chars), plain language, descriptive link text.
- **Flow-dependent layout:** Compact for Discovery; expanded for confirmations; action-heavy for approvals/rejections.
- **Reporter field:** Set Reporter (user who created) on Jira ticket when creating (FR5, PRD §7.2).
- **Green stack production URLs:** Replace placeholder URLs in config/green_stack.py with actual KB URLs for production.
- **Guided prompts:** Bot optionally guides with prompts aligned to Jira fields when extraction misses or user needs help (FR4).
- **User feedback on linking:** Lightweight feedback (thumbs up/down, "not relevant") for user correction of auto-linking (Architecture).
- **Semantic search:** LLM reasons over Jira/Confluence API results at request time; not keyword-only (FR3, NFR1, Architecture).
- **AgentCore memory:** Session/state via AgentCore Memory API; no separate DB (Architecture).
- **strands integration:** Tools wired to strands/AgentCore for NL extraction (Architecture).
- **Webhook retry queue:** SQS (or equivalent) for retries when Jira→Slack delivery fails (Architecture, Story 4.1).

### FR Coverage Map

| FR | Epic | Description |
|----|------|-------------|
| FR1 | Epic 2 | Natural-language discovery; parse intent, search Jira + KB |
| FR2 | Epic 2 | Return initiatives with summaries, links; highlight reuse |
| FR3 | Epic 2, 5 | Semantic search, rank by relevance; existing/partial/none (Epic 5: LLM over results) |
| FR4 | Epic 3, 5 | Trigger New Initiative; ask for description; optional prompts (Epic 5: guided prompts) |
| FR5 | Epic 3, 5 | Extract structured data; create Jira ticket (Epic 5: Reporter field) |
| FR6 | Epic 3 | Link related initiatives; attach KB pages; flag duplication |
| FR7 | Epic 3 | Slack confirmation with ticket link, summary, related initiatives |
| FR8 | Epic 4 | Approval: Slack message with standards, blueprints, KB, related |
| FR9 | Epic 4 | Rejection: reason, alternatives, links |
| FR10 | Epic 4 | Jira status changes reflected in Slack with explanations |
| FR11 | Epic 3, 4 | Maintain/surface links; highlight duplication risk |
| FR12 | Epic 3 | Dedup check before create; View existing / Create anyway / Cancel |
| FR13 | Epic 2+ | Respect Jira/KB permissions (bot service account) |
| FR14 | Epic 1+ | Audit logging (CloudWatch) |

## Epic List

### Epic 1: Project Foundation
Bot runs, receives Slack events, has skeleton tools and logging. Users and developers have a working bot foundation.

**FRs covered:** NFR3 (audit logging), NFR5 (ack 3s). Enables all epics.

**Implementation notes:** Initialize Bolt Python starter; project structure (listeners/, tools/, config/, flows/); AgentCore wiring; Jira/Confluence client stubs; CloudWatch structured logging.

### Epic 2: Discovery & Query
Users can ask questions in natural language and receive structured answers with links (existing/partial/none).

**FRs covered:** FR1, FR2, FR3.

**Implementation notes:** Entry via shortcuts, slash command, @mention. Semantic search (dynamic retrieval over Jira + Confluence). Block Kit: compact layout, labels, progress indicators.

### Epic 3: New Initiative Request
Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation.

**FRs covered:** FR4, FR5, FR6, FR7, FR11 (linking), FR12 (dedup check).

**Implementation notes:** Shortcut entry; free-text input; NL extraction; dedup check; Block Kit expanded layout.

### Epic 4: Status, Approval & Feedback
Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps.

**FRs covered:** FR8, FR9, FR10, FR11 (surfacing related + duplication risk).

**Implementation notes:** Jira status change → Slack notification; approval/rejection message formatting; Block Kit action-heavy layout.

### Epic 5: Remaining Architecture & Product Enhancements
Implement remaining architecture and product decisions so the bot meets full PRD and architecture.

**FRs covered:** FR3 (semantic search), FR4 (guided prompts), FR5 (Reporter field); Architecture gaps (AgentCore, strands, webhook retry, Green stack URLs, feedback UI).

**Implementation notes:** Seven stories ordered by dependency. Reporter and Green stack first; guided prompts and feedback next; semantic search, AgentCore/strands, webhook retry last.

---

## Epic 1: Project Foundation

Bot runs, receives Slack events, has skeleton tools and logging. Users and developers have a working bot foundation.

### Story 1.1: Initialize Bolt Python Project

As a developer,
I want a working Bolt for Python Slack bot scaffold,
So that I have the foundation for building Sidekick.

**Acceptance Criteria:**

**Given** a clean project directory
**When** I run `slack create sidekick-slack-bot --template slack-samples/bolt-python-starter-template`
**Then** the project initializes with `app.py`, `listeners/`, `manifest.json`, `pyproject.toml`, and runs via Socket Mode
**And** the app responds to a basic slash command or app_mention
**And** Ruff and pytest are configured per the starter

### Story 1.2: Add Project Structure and Config Skeleton

As a developer,
I want the project structure (listeners/, tools/, config/, flows/) and config skeleton,
So that I can organize code per the architecture.

**Acceptance Criteria:**

**Given** the Bolt starter is running (Story 1.1)
**When** I add `config/`, `tools/`, `flows/` directories and `config/settings.py`, `config/green_stack.py` stubs
**Then** the structure matches the architecture document
**And** config loads env vars (e.g., SLACK_BOT_TOKEN, SLACK_APP_TOKEN) with sane defaults for local dev
**And** listeners remain functional

### Story 1.3: Add Jira and Confluence Client Stubs

As a developer,
I want Jira and Confluence REST client stubs under `tools/`,
So that I can wire real integrations in later stories.

**Acceptance Criteria:**

**Given** the project structure exists (Story 1.2)
**When** I add `tools/jira/client.py` and `tools/confluence/client.py` with minimal stubs
**Then** each client has a placeholder method (e.g., `search_initiatives`, `search_kb`) that returns empty or mock data
**And** they follow naming conventions (snake_case, CapWords for classes)
**And** imports resolve without errors

### Story 1.4: Add Structured Logging and Audit Schema

As a developer,
I want CloudWatch-compatible structured logging with audit keys,
So that actions can be audited and traced (NFR3, FR14).

**Acceptance Criteria:**

**Given** the bot is running (Story 1.1–1.3)
**When** any listener or tool performs an action
**Then** logs use structured JSON with keys: `level`, `location`, `message`, `timestamp`, `service`
**And** audit actions include: `action` (ticket_create|slack_send|search|nl_extraction|error), `actor_id`, `resource_id`, `status`
**And** listeners call `ack()` within 3 seconds (NFR5)
**And** AWS Powertools Logger or structlog is used per architecture

---

## Epic 2: Discovery & Query

Users can ask questions in natural language and receive structured answers with links (existing/partial/none).

### Story 2.1: Discovery Flow Entry Points

As a software engineer,
I want to trigger discovery via shortcut, slash command, or @mention,
So that I can ask questions from anywhere in Slack.

**Acceptance Criteria:**

**Given** the bot is installed in the workspace
**When** I use a global/message shortcut, slash command (e.g., /discover), or @mention the bot in a channel/DM
**Then** the bot acknowledges immediately (ack within 3s) with ephemeral "Searching…" or posts in thread
**And** the user's message text is captured for the query
**And** thread_ts is used for multi-turn context
**And** the handler defers long work to a lazy listener or async task

### Story 2.2: Jira Initiatives Search Integration

As a developer,
I want the bot to search Jira AIPO initiatives for discovery queries,
So that users get relevant initiatives (FR1, FR2).

**Acceptance Criteria:**

**Given** the Jira client exists (Story 1.3) and has valid credentials
**When** the discovery flow invokes search with user query text
**Then** the bot calls Jira REST API (JQL or search endpoint) to find matching AIPO initiatives
**And** results include: key, summary, status, links
**And** the bot uses semantic/dynamic retrieval (LLM reasons over API results per architecture; no vector store)
**And** results are ranked by relevance
**And** search is performed with bot service account (FR13)

### Story 2.3: Confluence KB Search Integration

As a developer,
I want the bot to search Confluence (RDKB KB folder) for discovery queries,
So that users get relevant documentation links (FR1, FR2).

**Acceptance Criteria:**

**Given** the Confluence client exists (Story 1.3) and has valid credentials
**When** the discovery flow invokes search with user query text
**Then** the bot calls Confluence REST API to search the primary KB folder
**And** results include: page title, link, excerpt
**And** search uses bot service account
**And** results are combined with Jira results for ranking

### Story 2.4: Discovery Results and Block Kit Response

As a software engineer,
I want to receive discovery results in Slack with clear labels (existing/partial/none) and links,
So that I know whether a solution exists and can act (FR2, FR3).

**Acceptance Criteria:**

**Given** the bot has Jira and KB search results (Stories 2.2, 2.3)
**When** the bot posts the response
**Then** it uses Block Kit with structure: section → context → divider → actions
**And** each result is labeled as: Existing solution, Partial overlap, or No known solution
**And** each initiative has a "View AIPO-XXX" link button
**And** KB pages have descriptive links
**And** layout is compact per UX (Discovery flow)
**And** reuse opportunities are highlighted when applicable

---

## Epic 3: New Initiative Request

Users can describe an initiative in free text and receive a Jira ticket with dedup check and confirmation.

### Story 3.1: New Initiative Flow Entry and Free-Text Prompt

As a software engineer,
I want to trigger "New Initiative" and provide a short description in free text,
So that I can request a new tool or project with minimal friction (FR4).

**Acceptance Criteria:**

**Given** the bot is installed
**When** I use the "New Initiative" shortcut or equivalent entry
**Then** the bot asks for a short description (e.g., "Describe your initiative in a few sentences")
**And** I can submit free text (message or modal input)
**And** the bot acknowledges with "Analyzing… Checking for similar initiatives…"
**And** thread_ts is used for multi-turn flow
**And** the handler acks within 3 seconds

### Story 3.2: Deduplication Check Before Create

As a software engineer,
I want the bot to warn me if a similar initiative exists before creating a new ticket,
So that I can avoid duplicates (FR12).

**Acceptance Criteria:**

**Given** I have submitted a description (Story 3.1)
**When** the bot finds a strong match (similarity threshold) in Jira
**Then** the bot posts a Block Kit message: "Similar initiative exists: AIPO-XXX. Create anyway or view existing?"
**And** actions include: "View existing", "Create anyway", "Cancel"
**And** if I choose "View existing", I get a link to the existing ticket
**And** if I choose "Create anyway" or "Cancel", the flow proceeds accordingly
**And** if no strong match, the flow proceeds to ticket creation

### Story 3.3: NL Extraction and Jira Ticket Creation

As a software engineer,
I want the bot to extract structured data from my description and create a Jira Initiative ticket,
So that I get a ticket without filling out a long form (FR5, FR6).

**Acceptance Criteria:**

**Given** I have submitted a description and passed the dedup check (or no strong match)
**When** the bot processes my input
**Then** it extracts: Summary, Problem Statement, Description, Tech Stack (labels), Cross-team Impact, Tool/Project Type, Owning Team, Reporter
**And** it creates a Jira Initiative ticket in the AIPO project with those fields
**And** it links related initiatives and attaches relevant KB pages when possible
**And** it flags potential duplication in labels when partial overlap exists
**And** extraction uses LLM/NLU (AgentCore/strands) per architecture

### Story 3.4: New Initiative Confirmation Block

As a software engineer,
I want to receive a Slack confirmation with the ticket link and summary after my initiative is created,
So that I know it succeeded and can open the ticket (FR7).

**Acceptance Criteria:**

**Given** a Jira ticket was created (Story 3.3)
**When** the bot posts the confirmation
**Then** it uses Block Kit with expanded layout: section (summary) → context (metadata) → divider → actions
**And** the block includes: ticket key, summary, status
**And** actions include "Open AIPO-XXX" link
**And** related initiatives are listed if any
**And** a duplication note is included if partial overlap was flagged

---

## Epic 4: Status, Approval & Feedback

Users receive Slack notifications on approval/rejection with standards, alternatives, and next steps.

### Story 4.1: Jira Status Change Detection

As a developer,
I want the bot to detect when an AIPO initiative's status changes (approved/declined),
So that we can trigger Slack notifications (FR8, FR9, FR10).

**Acceptance Criteria:**

**Given** the bot is deployed and connected to Jira
**When** an AIPO initiative status changes to Approved or Declined
**Then** the bot receives the event (via webhook or polling as implemented)
**And** the requester (reporter) is identified for targeting the Slack message
**And** the event includes: initiative key, new status, approval/rejection metadata (reason, standards, etc.)
**And** failed deliveries are retried (queue recommended per architecture)

### Story 4.2: Approval Notification Message

As a software engineer,
I want to receive a Slack message when my initiative is approved, with standards and next steps,
So that I can start implementation quickly (FR8, FR11).

**Acceptance Criteria:**

**Given** an initiative was approved (Story 4.1)
**When** the bot sends the Slack message to the requester
**Then** the message uses Block Kit with action-heavy layout
**And** it includes: approval confirmation, required standards (Green stack links), blueprint links if relevant, KB references
**And** it lists related initiatives to collaborate with; duplication risk is flagged where applicable (e.g., "AIPO-101 — potential overlap")
**And** actions include: "View standards", "Related initiatives", "Start implementation"
**And** the message is sent as DM or in the original request thread

### Story 4.3: Rejection Notification Message

As a software engineer,
I want to receive a Slack message when my initiative is declined, with reason and alternatives,
So that I know what to do next (FR9).

**Acceptance Criteria:**

**Given** an initiative was declined (Story 4.1)
**When** the bot sends the Slack message to the requester
**Then** the message includes: reason for rejection, suggested alternatives (reuse existing tools)
**And** it includes links to relevant initiatives or docs
**And** it uses Block Kit with action-heavy layout
**And** actions include: "View alternatives", "Suggested docs"
**And** the tone is helpful and non-bureaucratic per UX principles

### Story 4.4: Generic Status Update Message

As a software engineer,
I want to receive Slack notifications for other Jira status changes (e.g., In Progress, Backlog),
So that I stay informed (FR10).

**Acceptance Criteria:**

**Given** an AIPO initiative status changes to a non-approval/decline state
**When** the bot sends the notification
**Then** the message uses clear, human-readable explanations
**And** it includes a link to the Jira ticket
**And** it follows the same Block Kit structure and layout principles

---

## Epic 5: Remaining Architecture & Product Enhancements

Implement remaining architecture and product decisions so the bot meets full PRD and architecture.

### Story 5.1: Reporter Field on Ticket

As a software engineer,
I want the Reporter (user who created the ticket) to be set when creating a Jira Initiative,
So that ticket attribution is correct and the requester can be notified on status changes (FR5).

**Acceptance Criteria:**

**Given** the ticket creation flow exists (Story 3.3)
**When** the bot creates a Jira Initiative ticket
**Then** the Reporter field is set to the Slack user who submitted the request
**And** Slack user ID is mapped to Jira user (via Jira user lookup, email, or account ID) where possible
**And** if mapping fails, the ticket is still created and the failure is logged
**And** the requester can be identified for status notifications (Story 4.1)

### Story 5.2: Green Stack Production URLs

As a developer,
I want configurable Green stack and KB reference URLs in production,
So that approval messages show real standards links without code changes (Architecture).

**Acceptance Criteria:**

**Given** config/green_stack.py exists with placeholder URLs
**When** I deploy to production
**Then** GREEN_STACK and KB_REFERENCES are configurable via env vars or SSM
**And** placeholder example.com URLs are replaced with actual KB URLs for the environment
**And** approval notification (Story 4.2) uses these URLs when building the message
**And** documentation describes how to configure URLs per environment

### Story 5.3: Guided Prompts for New Initiative

As a software engineer,
I want the bot to optionally guide me with prompts aligned to Jira fields when extraction is incomplete,
So that I can provide missing information without filling a long form (FR4).

**Acceptance Criteria:**

**Given** I have submitted a description in the New Initiative flow (Story 3.1)
**When** extraction returns missing or low-confidence fields (e.g., Cross-team Impact, Tool/Project Type)
**Then** the bot may ask a follow-up question aligned to that Jira field (e.g., "Is this single team or multi-team?")
**And** prompts are conversational and minimal; no long modal forms
**And** the flow remains in thread; thread_ts used for multi-turn context
**And** after clarification (or user skips), ticket creation proceeds (Story 3.3)
**And** guided prompts are optional; free-text-only path still works

### Story 5.4: Feedback (Thumbs Up/Down) on Linking

As a software engineer,
I want to give lightweight feedback on auto-linked initiatives (thumbs up/down, "not relevant"),
So that the bot can improve linking over time and I can correct mistakes (Architecture).

**Acceptance Criteria:**

**Given** the bot surfaces related initiatives (e.g., in ticket confirmation, discovery results, approval message)
**When** I view a linked initiative
**Then** I can optionally react with thumbs up, thumbs down, or "not relevant"
**And** feedback is captured and logged (action, actor_id, resource_id, initiative_key)
**And** feedback does not block the flow; it is asynchronous
**And** Block Kit includes action buttons for feedback where appropriate
**And** feedback storage is defined (e.g., CloudWatch structured log or future feedback store)

### Story 5.5: Semantic Search (LLM Over Results)

As a software engineer,
I want discovery results to be semantically ranked and categorized by an LLM,
So that I get relevant results even when my query doesn't match keywords exactly (FR3, NFR1).

**Acceptance Criteria:**

**Given** the discovery flow has raw Jira and Confluence API results (Stories 2.2, 2.3)
**When** the bot prepares the response
**Then** an LLM reasons over the results to rank by relevance and assign labels (Existing solution, Partial overlap, No known solution)
**And** the LLM uses the user query and result content; no vector store or pre-indexing
**And** results are ordered by relevance before building Block Kit blocks
**And** latency is acceptable (e.g., progress indicator "Searching…" covers wait)
**And** extraction uses Bedrock or equivalent per architecture

### Story 5.6: AgentCore Memory & strands Integration

As a developer,
I want session and state managed via AgentCore memory and tools wired to strands,
So that multi-turn flows have persistent context and NL extraction uses the approved stack (Architecture).

**Acceptance Criteria:**

**Given** the bot supports multi-turn flows (New Initiative, Discovery)
**When** a user interacts in a thread
**Then** session/thread state is stored via AgentCore Memory API (namespace: actor_id, session_id/thread_ts)
**And** tools/jira, tools/confluence, tools/extraction are callable by strands/AgentCore
**And** NL extraction (Story 3.3) uses strands or AgentCore for initiative extraction
**And** no separate DynamoDB, Redis, or PostgreSQL for session state
**And** AgentCore limits are documented; fallback behavior if memory unavailable

### Story 5.7: Webhook Retry Queue (SQS)

As a developer,
I want failed Jira webhook→Slack deliveries to be retried via a queue,
So that status notifications are reliably delivered even when Slack or the bot is temporarily unavailable (Architecture, Story 4.1).

**Acceptance Criteria:**

**Given** the Jira webhook handler receives status change events (Story 4.1)
**When** run_status_notify fails (e.g., Slack API error, timeout)
**Then** the event is sent to an SQS queue (or equivalent) for retry
**And** a consumer processes the queue with exponential backoff
**And** failed messages are retried up to a configured limit before dead-letter
**And** the webhook handler returns 200 to Jira promptly to avoid Jira retries
**And** retry configuration (max attempts, backoff) is documented
