---
stepsCompleted: [1, 2, 3, 4, 5, 6, 7, 8, 9]
inputDocuments: ["ai-internal-enablement-slack-bot-prd.md"]
workflowType: 'ux-design'
project_name: 'sidekick'
user_name: 'ai-experience'
date: '2026-02-17'
---

# UX Design Specification sidekick

**Author:** ai-experience
**Date:** 2026-02-17

---

## Executive Summary

### Project Vision

A Slack-based governance bot that makes discovering internal tools and requesting new initiatives seamless for developers. The bot lives where developers already work (Slack), reducing context switching and bureaucratic friction. It connects Jira (AIPO) and Confluence (KB) so users can search, request, and track initiatives through natural conversation.

### Target Users

- **Software Engineers** — Primary consumers; want quick answers ("Is there a tool for X?") and simple request flows
- **Tech Leads & Architects** — Need oversight, related initiatives, and standards references
- **AI Internal Enablement reviewers** — Receive structured requests and status updates

All are technical; comfortable with Slack. Use case is in-flow enablement, not deep administrative work.

### Key Design Challenges

- **Slack as the surface** — Constrained to messages, blocks, buttons, modals, shortcuts. No custom web UI. Must fit within Slack's interaction model (threads, ephemeral vs channel posts, 3s ack).
- **Progressive disclosure vs completeness** — New Initiative flow must collect many Jira fields but stay conversational. Balance guided prompts with free-text extraction.
- **Clarity in bot responses** — Discovery results must clearly distinguish "existing solution" / "partial overlap" / "no known solution." Approval/rejection messages need human-readable explanations and next steps.

### Design Opportunities

- **Conversational discovery** — Natural-language queries instead of form-based search; feels like asking a colleague
- **Low-friction requests** — Free text → structured ticket; optional guided prompts reduce cognitive load
- **Embedded in workflow** — Notifications and status updates arrive where developers already are

---

## Core User Experience

### Defining Experience

**Primary action:** Discovery query—users ask in natural language and receive a relevant answer. Example: "Is there an internal tool for feature flags?" This drives the most value: fast answers without opening Jira or Confluence.

**Secondary action:** New Initiative request—users describe an idea in free text; the bot extracts structured data and creates a Jira ticket with minimal friction. Must remain conversational; avoid long forms.

**Tertiary:** Status updates—users receive approval/rejection notifications with clear next steps and links.

### Platform Strategy

- **Primary:** Slack (messages, shortcuts, modals, buttons). Keyboard-driven; desktop use.
- **Secondary:** Cursor (same flows, adapted UX); optional for MVP.
- **Constraints:** Slack Block Kit, 3s ack rule, threads for multi-turn flows. No custom web UI.
- **Offline:** Not required.

### Effortless Interactions

- **Discovery:** Type a question; get results. No forms, no search screens.
- **Request:** Describe the initiative; bot extracts fields. Guided prompts only when needed.
- **Status:** Notifications arrive in Slack with direct links and explanations.

### Critical Success Moments

- **Discovery:** User receives a clear "Yes, here's X" or "No known solution" or "Partial overlap with Y" with links.
- **New Initiative:** User submits text; bot confirms with ticket link and summary. No back-and-forth about missing fields.
- **Approval:** User receives standards, blueprints, and related initiatives so they can start immediately.

### Experience Principles

- **Conversational first** — Natural language over forms; ask only what's needed.
- **In-flow** — User stays in Slack; no context switching.
- **Clear outcomes** — Every response includes a next step or link.
- **Progressive disclosure** — Start simple; add detail only when necessary.

---

## Desired Emotional Response

### Primary Emotional Goals

- **Unblocked and productive** — Users feel they can move forward quickly, without bureaucratic friction.
- **Supported, not policed** — The bot feels like a helpful colleague, not a compliance gate.
- **Confident and informed** — Users know where they stand and what to do next.

### Emotional Journey Mapping

- **First discovery:** "This is easy" — minimal effort to get an answer or submit a request.
- **During use:** "I'm in flow" — no context switching; stays in Slack.
- **After task:** "I'm set up" — clear confirmation, links, next steps.
- **If rejection:** "I know what to do" — explanation and alternatives.
- **Return use:** "This just works" — consistent, predictable.

### Micro-Emotions

- **Confidence over confusion** — Clear labels: existing solution / partial overlap / no known solution.
- **Trust over skepticism** — Transparent extraction summaries and rationale.
- **Relief over anxiety** — Governance feels lightweight, not bureaucratic.

### Design Implications

- **Unblocked** → Fast responses, "Searching…" indicators, clear results with links.
- **Supported** → Friendly tone, suggested alternatives on rejection, progressive prompts.
- **Confident** → Explicit status, concise summaries, consistent message structure.
- **Avoid** → Jargon, long forms, cryptic rejections, dead ends.

### Emotional Design Principles

- **Enabling, not bureaucratic** — PRD: "Friendly, enabling tone (not bureaucratic)."
- **Transparency** — Always explain what was found or done and why.
- **Clarity over cleverness** — Straightforward, scannable responses.
- **Progressive reassurance** — Each step confirms progress and next actions.

---

## UX Pattern Analysis & Inspiration

### Inspiring Products Analysis

**Slack (primary platform):**
- Keeps users in-flow with no context switching; threads keep conversations organized.
- Shortcuts and slash commands surface common actions quickly.
- Block Kit enables structured messages, buttons, modals—scannable, actionable.
- Ephemeral vs channel posts control visibility and noise.
- **Transferable:** Threads for multi-turn flows; shortcuts for entry; blocks for structured responses.

**ChatGPT / Claude (conversational AI):**
- Natural-language input with minimal UI; users ask, system answers.
- Progressive loading ("Thinking…") reduces perceived wait.
- Clear separation of query and answer; scannable, link-rich responses.
- **Transferable:** Plain-language prompts; progress indicators during processing; concise, link-based results.

**Linear / Jira (developer workflow):**
- Keyboard-first, fast search; status labels and links everywhere.
- Short, structured summaries with links to detail; no walls of text.
- **Transferable:** Explicit status labels (existing / partial / none); direct links; concise summaries.

### Transferable UX Patterns

**Conversational patterns:**
- Single input → response; no multi-screen forms for discovery.
- Short prompts over long instructions; e.g., "Describe your initiative" vs field-by-field forms.
- "Searching…" / "Working on it…" for async operations.

**Slack-specific patterns:**
- Thread-based flows to keep channels clean.
- Block layout: section + context + actions (buttons/links).
- Ephemeral messages for user-specific results; channel posts for shared updates.

**Clarity patterns:**
- Explicit result types: "Existing solution" / "Partial overlap" / "No known solution."
- Bullet lists for multiple results; one link per initiative.
- Confirmation blocks: summary, ticket link, next steps.

### Anti-Patterns to Avoid

- **Long modal forms** — conflicts with conversational, progressive disclosure.
- **Unclear rejection** — "Request declined" without reason or alternatives.
- **Raw Jira links only** — add short context and labels.
- **No loading feedback** — 5–10s wait with no message causes drop-off.
- **Jargon** — use plain language; avoid "AIPO initiative" in user-facing text.

### Design Inspiration Strategy

**Adopt:**
- Slack threads for multi-turn flows; Block Kit for structure.
- Conversational Q&A for discovery (user asks, bot answers).
- Progressive loading indicators for async operations.
- Status labels and direct links for discovery results.

**Adapt:**
- Modals only when necessary (e.g., New Initiative guided prompts); primary path stays conversational.
- Slack shortcuts for entry ("New Initiative", "Search") instead of slash commands only.

**Avoid:**
- Long forms; multi-step wizards.
- Cryptic error or rejection messages.
- Overly formal or bureaucratic tone.

---

## Design System Foundation

### 1.1 Design System Choice

**Slack Block Kit + Bolt SDK Patterns**

Sidekick runs entirely within Slack. The design system is Slack Block Kit (Slack's message layout format) combined with Bolt SDK patterns—not a web UI framework (Material, MUI, etc.).

### Rationale for Selection

- **Platform-native** — Block Kit is Slack's standard; no custom web UI
- **Consistency** — Slack's built-in components (sections, context, actions, modals) ensure familiar UX
- **Aligned with inspiration** — Step 5 called for Block Kit, threads, structured blocks
- **Implementation** — Bolt chosen in architecture; Block Kit is the native message format
- **Accessibility** — Slack handles accessibility for Block Kit components

### Implementation Approach

- **Messages:** All bot responses use Block Kit JSON (section, context, divider, actions, inputs)
- **Modals:** Only when needed (e.g., New Initiative guided prompts) via `views.open`
- **Home tab:** Optional; for shortcuts and recent activity
- **Tokens:** Slack's built-in typography and spacing; no custom design tokens beyond copy/structure

### Customization Strategy

- **Brand:** Sidekick naming, icon, short taglines where appropriate
- **Tone:** Conversational, friendly copy (per PRD principles)—no visual customization
- **Structure:** Consistent block ordering—header/summary → context → actions—for scannability
- **Extensions:** Reusable block templates (e.g., discovery result card, ticket confirmation) for consistency

---

## 2. Core User Experience

### 2.1 Defining Experience

**"Ask in Slack; get an answer or a ticket."**

The defining interaction is natural-language discovery: users type a question in Slack and get a structured answer (existing solution / partial overlap / no known solution) with links. Secondary flow: describe an initiative in free text → bot extracts fields and creates a Jira ticket with confirmation. Both flows live in Slack threads; no forms, no external apps.

### 2.2 User Mental Model

- **Current pain:** Users search Jira/Confluence manually or ask colleagues; both are slow and inconsistent.
- **Expectation:** "Like asking a knowledgeable colleague"—one question, one answer.
- **Confusion risks:** Unclear result types (existing vs partial vs none); opaque rejections; missing links.
- **Shortcuts:** Users expect shortcuts/slash commands; Block Kit blocks feel familiar from other Slack bots.

### 2.3 Success Criteria

- **Discovery:** User receives a scannable response within ~5–10s with explicit labels (existing/partial/none) and links.
- **New Initiative:** User submits free text; bot confirms with ticket link and summary in one reply.
- **Approval/Rejection:** User receives explanation and next steps (standards, alternatives, links).
- **Feedback:** "Searching…" or "Creating ticket…" during processing to avoid drop-off.

### 2.4 Novel UX Patterns

- **Established:** Conversational Q&A; Slack Block Kit; threaded flows; progress indicators.
- **Adaptation:** Free text → structured ticket (AI extraction) instead of form fields—familiar "describe it" input with novel backend.
- **No novel UI:** No new interaction paradigms; rely on Slack-native patterns.

### 2.5 Experience Mechanics

**Discovery:**
1. **Initiation:** Shortcut, slash command, or @mention.
2. **Interaction:** User types question; bot acknowledges ("Searching…"); bot posts result blocks (sections + links).
3. **Feedback:** Explicit labels; bullet list; one link per initiative.
4. **Completion:** User clicks link or asks follow-up in thread.

**New Initiative:**
1. **Initiation:** Shortcut or "New Initiative" in thread.
2. **Interaction:** User describes in free text; bot may prompt for missing fields conversationally.
3. **Deduplication check:** Bot searches for similar initiatives; if strong match, warns user ("Similar initiative exists: AIPO-42. Create anyway or view existing?") with View existing / Create anyway / Cancel.
4. **Feedback:** "Creating ticket…"; then confirmation block with summary + link (+ related initiatives, duplication note if partial overlap).
5. **Completion:** Ticket link; next step (e.g., "Add details in Jira if needed").

---

## Visual Design Foundation

### Color System

- **Platform-controlled** — Slack applies workspace theme; Block Kit elements (sections, context, buttons) use Slack's styling.
- **Semantic use** — Use Slack's built-in semantic elements (e.g., `section` for content, `context` for metadata) rather than custom colors.
- **Accessibility** — Slack ensures Block Kit meets contrast and accessibility requirements.
- **No custom palette** — No design tokens; Sidekick inherits Slack's visual system.

### Typography System

- **Platform-controlled** — Slack renders message text with its typography.
- **Copy guidelines** — Short headings (≤60 chars for section titles); concise body text; bullet lists for multiple items.
- **Readability** — Avoid walls of text; use section blocks and dividers to break content.
- **Hierarchy** — `mrkdwn` for emphasis (`*bold*`); structure via blocks rather than font size.

### Spacing & Layout Foundation

- **Block structure** — Consistent order: section (summary) → context (metadata) → divider → actions (buttons/links).
- **Spacing** — Slack's default block margins; use `divider` blocks between logical groups.
- **Density** — Favor scannability; one section per result; avoid cramming multiple ideas into one block.
- **No grid** — Slack messages are vertical stacks; no custom grid.

### Accessibility Considerations

- **Slack compliance** — Block Kit components follow Slack's accessibility guidelines.
- **Copy clarity** — Plain language; no jargon; explicit labels (existing/partial/none).
- **Link context** — Descriptive link text (e.g., "View AIPO-123" not raw URLs).
- **Button labels** — Action-oriented, short labels.

---

## Design Direction Decision

### Design Directions Explored

| Direction | Layout style | Best for |
|-----------|--------------|----------|
| **1. Compact** | Minimal blocks, short copy, few dividers | Fast discovery results |
| **2. Expanded** | More context blocks, structured metadata | New Initiative confirmation with full summary |
| **3. Action-heavy** | Primary focus on buttons/links | Approval/rejection with next steps |
| **4. Conversational** | Flowing copy, fewer buttons | Free-form AI answers, summaries |

### Chosen Direction

**Flow-dependent combination:** Use each style where it fits.
- **Discovery** → Compact: explicit labels, short summaries, one link per result
- **New Initiative confirmation** → Expanded: full ticket summary, metadata, extraction note
- **Approval/Rejection** → Action-heavy: standards, related initiatives, clear CTA buttons

### Design Rationale

- Discovery is high-volume; compact blocks make results easy to skim
- Confirmations need clarity; expanded blocks reduce confusion
- Approvals/rejections drive action; buttons and links support next steps
- Conversational style available for rich AI answers, but secondary to structured blocks

### Implementation Approach

- Create reusable block templates per flow: `discovery_result`, `ticket_confirmation`, `approval_notification`, `rejection_notification`
- Consistent block structure: section (summary) → context → divider → actions
- Vary density per template: compact vs expanded per flow

---

## User Journey Flows

### 1. Discovery & Query Flow

**Goal:** User asks a question in natural language and receives a structured answer (existing/partial/none) with links. This flow *is* the "check for existing initiative" — use it proactively before requesting something new.

**Entry points:** Shortcut, slash command, @mention in DM or channel.

**Flow:**
1. User types question (e.g., "Is there a tool for feature flags?")
2. Bot acknowledges immediately ("Searching…") — ephemeral or in thread
3. Bot searches Jira + KB (semantic search)
4. Bot posts result blocks: label (existing/partial/none), summary, links per initiative
5. User clicks link or asks follow-up in thread

```mermaid
flowchart TD
    A[User: Question] --> B[Bot: Searching…]
    B --> C{Results?}
    C -->|Existing| D[Label: Existing solution]
    C -->|Partial| E[Label: Partial overlap]
    C -->|None| F[Label: No known solution]
    D --> G[Block: summary + links]
    E --> G
    F --> G
    G --> H[User: Click link / Follow-up]
```

### 2. New Initiative Request Flow

**Goal:** User describes an initiative in free text; bot extracts fields, checks for duplicates, and creates a Jira ticket.

**Entry points:** Shortcut "New Initiative", slash command, or button in thread.

**Flow:**
1. User triggers New Initiative
2. Bot asks for short description (free text)
3. User submits text
4. Bot acknowledges ("Analyzing… Checking for similar initiatives…")
5. Bot extracts fields and searches Jira for similar initiatives (deduplication check)
6. **If strong match found:** Bot warns "Similar initiative exists: [AIPO-42]. Create anyway or view existing?" → User chooses: View existing / Create anyway / Cancel
7. **If no strong match or user confirms create:** Bot creates Jira ticket, links related initiatives, flags potential duplication in labels if partial overlap
8. Bot posts confirmation: ticket link, summary, related initiatives (and duplication note if applicable)

```mermaid
flowchart TD
    A[User: New Initiative] --> B[Bot: Describe your initiative]
    B --> C[User: Free text]
    C --> D[Bot: Analyzing… Checking for similar initiatives]
    D --> E[Extract fields + Search Jira for similar]
    E --> F{Similar initiative found?}
    F -->|Strong match| G[Bot: Similar exists — AIPO-42. Create anyway?]
    G --> H{User choice}
    H -->|View existing| I[Link to AIPO-42]
    H -->|Create anyway| K
    H -->|Cancel| J[End]
    F -->|No / Partial only| K[Create Jira ticket + link related + flag dup in labels]
    K --> L[Bot: Confirmation + link + related initiatives]
    L --> M[User: Open Jira or done]
```

### 3. Status, Approval & Feedback Flow

**Goal:** User receives approval or rejection with clear next steps and links. Duplication risk must be explicitly highlighted when surfacing related initiatives (PRD 7.4).

**Entry points:** Bot-initiated (Jira webhook → status change).

**Flow:**
1. Initiative status changes in Jira (approved/declined)
2. Bot sends Slack DM or thread reply to requester
3. **Approval:** Confirmation + standards links + blueprint + related initiatives (flag duplication risk where applicable: e.g., "AIPO-101 — potential overlap") + CTAs
4. **Rejection:** Reason + alternatives + suggested initiatives/docs
5. User clicks through to standards, Jira, or related initiatives

```mermaid
flowchart TD
    A[Jira: Status change] --> B[Bot: Notify requester]
    B --> C{Status?}
    C -->|Approved| D[Block: Approved + standards + blueprint]
    C -->|Declined| E[Block: Reason + alternatives]
    D --> F[Actions: View standards, Related initiatives]
    E --> G[Actions: View alternatives, Suggested docs]
    F --> H[User: Start implementation]
    G --> H
```

### Journey Patterns

- **Entry:** Shortcuts and slash commands for Discovery and New Initiative; status flow is push-only
- **Acknowledgment:** "Searching…" / "Analyzing…" / "Creating ticket…" before async work
- **Deduplication:** (1) Discovery = proactive check for existing initiatives — suggest before New Initiative. (2) New Initiative = checks for similar before creating; user chooses View existing / Create anyway / Cancel on strong match. (3) Approval = surface related initiatives and explicitly flag duplication risk where applicable
- **Block structure:** section → context → divider → actions (per design direction)
- **Recovery:** Conversational prompts for missing fields; on errors, clear message + retry or "Ask in thread"

### Flow Optimization Principles

- **Minimize steps:** Discovery = 1 question → 1 reply; New Initiative = 1 description → optional dedup prompt → optional field prompts → confirmation
- **Reduce cognitive load:** Free text over forms; guided prompts only when extraction fails; dedup prompt only on strong match
- **Clear feedback:** Labels (existing/partial/none), progress indicators, explicit next steps
- **Error handling:** Human-readable errors; suggest retry or thread follow-up

---

<!-- UX design content will be appended sequentially through collaborative workflow steps -->
