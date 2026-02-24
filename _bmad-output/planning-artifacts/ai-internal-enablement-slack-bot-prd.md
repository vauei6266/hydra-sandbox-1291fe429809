---
stepsCompleted: []
inputDocuments: ["Confluence - AI Internal Enablement Slack Bot PRD"]
workflowType: 'prd'
source: "https://cloudinary.atlassian.net/wiki/spaces/RDKB/pages/4166778883/AI+Internal+Enablement+Slack+Bot+PRD"
---

# AI Internal Enablement Slack Bot – PRD

## 1. Background & Context

As part of the CTO AI Internal Enablement program, we aim to make the process of discovering existing internal tools and requesting new internal tools or projects **as seamless and developer-friendly as possible**.

The Internal Enablement program should be embedded directly into developers' daily workflows. Slack (and Cursor) are the primary interfaces used by developers, and therefore will serve as the main entry point for interacting with governance processes.

This PRD defines the requirements for a **Slack-based Governance Bot** that integrates with Jira, the internal Knowledge Base (KB), and internal standards.

---

## 2. Goals & Objectives

### Primary Goals

1. **Discovery & Reuse**
   Enable users to easily discover existing internal projects, tools, services, and documentation.

2. **Seamless New Initiative Requests**
   Allow users to request a new internal tool or project using natural language, with minimal friction.

3. **Fast Enablement After Approval**
   Once approved, provide developers with everything they need to start quickly: standards, blueprints, references, and related initiatives.

4. **Clear Feedback & Transparency**
   Ensure users always understand the status of their request and the rationale behind decisions.

---

## 3. Non-Goals

* The bot is not responsible for implementing the tools or projects
* The bot does not replace Jira as the system of record
* The bot does not make autonomous approval decisions (human-in-the-loop required)

---

## 4. Users & Personas

### Primary Users

* Software Engineers
* Tech Leads
* Architects
* AI Internal Enablement program reviewers

---

## 5. High-Level Capabilities

The bot supports **three main flows**:

1. **Query & Discovery Flow**
   Ask questions about existing projects, tools, and the Knowledge Base.

2. **New Initiative Request Flow**
   Submit a request for a new internal tool / project using free text in AIPO.

3. **Status, Approval & Feedback Flow**
   Receive Slack notifications on approval, rejection, and related initiatives.

These flows must also be available via **Cursor**, using the same backend logic. Cursor is a nice-to-have secondary interface and is not mandatory.

---

## 6. Data Sources & Integrations

### Jira

* Source of truth for: For checking internal tools and future planning, we review the Jira AIPO project to see if similar work exists or is already planned.

    * Existing Initiatives (AIPO Project)
    * Initiative metadata (owners, stack, status)
    * Relationships between initiatives

### Knowledge Base (KB)

* Confluence / internal docs
* Internal Service Blueprints
* CTO Tech Standards
* Playbooks and guidelines. Primary KB folder: [https://cloudinary.atlassian.net/wiki/spaces/RDKB/folder/4115136542](https://cloudinary.atlassian.net/wiki/spaces/RDKB/folder/4115136542)

### Slack

* Primary user interface
* Interactive messages, buttons, and forms

### Cursor

* Secondary interface
* Same flows, adapted to Cursor UX

---

## 7. Detailed Functional Requirements

### 7.1 Discovery & Query Flow

**Description:**
Users can ask the bot questions in natural language to discover existing initiatives, tools, and documentation.

**Examples:**

* "Is there an internal tool for feature flags?"
* "What AI tools are approved for internal use?"
* "Do we already have something for permissions management?"

**Bot Behavior:**

* Parse intent and keywords
* Search Jira initiatives and KB
* Return:

    * Relevant initiatives (with short summaries)
    * Links to Jira issues
    * Links to KB documentation

* Highlight reuse opportunities when applicable

**Requirements:**

* Semantic search (not keyword-only)
* Rank results by relevance
* Clear differentiation between:

    * Existing solution
    * Partial overlap
    * No known solution

---

### 7.2 New Initiative Request Flow

**Description:**
Users request a new internal tool or project using free-text input in Slack (or Cursor).

**User Flow:**

1. User triggers "New Initiative" flow
2. Bot asks for a short free-text description
3. Bot optionally guides the user with prompts aligned to Jira fields
4. Bot analyzes input and extracts structured data
5. Bot creates a Jira Initiative ticket

**Required Extracted Fields:**

* Summary **(Text)**
* Problem Statement **(Text)**
* Description **(Text)**
* Tech Stack - Add all relevant tech stack items to be used in the project - Programming Languages, Frameworks, Databases, Infrastructure/Platform, AI Models/Providers **(Labels)**
* Cross-team Impact **(Drop Down List)**

    * Single team
    * Multiple teams
    * CTO/R&D Wide

* Tool/Project Type **(Drop Down List)**

    * Internal Tool
    * Internal Service
    * Platform Capability
    * Automation Solution
    * Shared Library / SDK

* Owning Team **(Text)**
* Reporter - the user who created the ticket **(User Field)**
* Labels - anything the AI think should be tagged separately **(Labels)**

**Enhancements:**

* Bot automatically:

    * Links related existing initiatives
    * Attaches relevant KB pages (standards, blueprints)
    * Flags potential duplication (labels field)

**Output:**

* Jira ticket created
* Slack confirmation with:

    * Ticket link
    * Summary of extracted information
    * Linked related initiatives

---

### 7.3 Approval, Rejection & Status Updates

**Approval Flow:**

* When a Jira Initiative is approved:

    * Bot sends a Slack message to the requester
    * Message includes:

        * Approval confirmation
        * Required standards (Green stack)
        * Links to Internal Service Blueprint (if relevant)
        * Relevant KB references
        * Related initiatives to collaborate with

**Rejection / Decline Flow:**

* When an initiative is declined:

    * Bot sends a Slack message explaining:

        * Reason for rejection
        * Suggested alternatives (reuse existing tools)
        * Links to relevant initiatives or docs

**Status Updates:**

* Status changes in Jira are reflected in Slack
* Clear, human-readable explanations required

---

### 7.4 Initiative Linking & Deduplication

* Bot automatically maintains links between related initiatives
* Related initiatives surfaced to:

    * Requesters
    * Reviewers

* Duplication risk explicitly highlighted

---

## 8. UX & Interaction Principles

* Conversational, not form-heavy
* Minimal required user input
* Progressive disclosure (ask only what's needed)
* Clear next steps at every stage
* Friendly, enabling tone (not bureaucratic)

---

## 9. Security & Permissions

* Respect Jira and KB access permissions
* Users only see initiatives and docs they are allowed to see
* Actions logged for auditability
