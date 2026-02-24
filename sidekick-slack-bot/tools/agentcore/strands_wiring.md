# Strands/AgentCore Tool Wiring (Story 5.6)

Architecture: "Tools called by strands/AgentCore on demand." [Source: architecture.md#API & Communication Patterns]

## Callable Tools

The following tools expose callable functions for strands/AgentCore integration:

| Tool | Module | Function | Purpose |
|------|--------|---------|---------|
| search_jira_initiatives | tools.jira.search_initiatives | `search_jira_initiatives(query, actor_id)` | Search Jira AIPO initiatives by query |
| search_confluence_kb | tools.confluence.search_kb | `search_confluence_kb(query, actor_id)` | Search Confluence KB by query |
| extract_initiative | tools.extraction.extractor | `extract_initiative(description, actor_id)` | NL extraction → ExtractionResult |

## Bolt Listener Wiring (Current)

Bolt listeners call tools directly from flows:

- `flows.discovery` → `search_jira_initiatives`, `search_confluence_kb`, `rank_discovery_results`
- `flows.ticket_creation` → `extract_initiative`, `post_guided_prompt`
- `flows.new_initiative` → `run_ticket_creation` (which uses extraction)

## Strands Agent Integration Pattern

To wire tools to a strands Agent:

```python
from strands import Agent
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager

# Register tools
from tools.jira.search_initiatives import search_jira_initiatives
from tools.confluence.search_kb import search_confluence_kb
from tools.extraction.extractor import extract_initiative

config = AgentCoreMemoryConfig(
    memory_id=MEM_ID,
    session_id=session_id,
    actor_id=actor_id,
)
session_manager = AgentCoreMemorySessionManager(config, region_name=region)
agent = Agent(
    system_prompt="...",
    session_manager=session_manager,
    tools=[search_jira_initiatives, search_confluence_kb, extract_initiative],
)
```

## Session State

Session/thread state is stored via `tools.agentcore.memory` (AgentCore Memory API when configured; in-memory fallback otherwise).
