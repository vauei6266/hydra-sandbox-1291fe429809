import logging
import os
from contextlib import contextmanager
from typing import Dict, Generator

from strands import Agent
from ag_ui_strands import StrandsAgent
from bedrock_agentcore.memory.integrations.strands.config import (
    AgentCoreMemoryConfig,
    RetrievalConfig,
)
from bedrock_agentcore.memory.integrations.strands.session_manager import (
    AgentCoreMemorySessionManager,
)

from model import load_model
from prompts import SYSTEM_PROMPT
from mcp_client import get_all_cloudinary_mcp_tools


class AgentBuilder:
    """Builds and manages agent instances with session-based caching."""

    def __init__(self, logger: logging.Logger | None = None):
        self._logger = logger or logging.getLogger(__name__)
        self._model = load_model()
        self._memory_id = os.getenv("BEDROCK_AGENTCORE_MEMORY_ID") or os.getenv("MEMORY_ID")
        self._region = os.getenv("AWS_REGION")
        self._use_local_cache = os.getenv("LOCAL_SESSION_CACHE", "false").lower() == "true"
        
        self._agents_cache: Dict[str, StrandsAgent] = {}
        self._mcp_clients_cache: Dict[str, list] = {}

    @contextmanager
    def get_agent(
        self, session_id: str, actor_id: str = "agent-user", **credentials
    ) -> Generator[StrandsAgent, None, None]:
        """Get or create an agent for the session.
        
        Context manager that yields a configured agent and automatically
        cleans up MCP clients when the context exits.
        
        Args:
            session_id: Unique session identifier
            actor_id: Actor identifier for memory retrieval
            **credentials: MCP client credentials (cloudinary_url, cloud_name, etc.)
            
        Yields:
            Configured StrandsAgent instance
        """
        try:
            if self._use_local_cache:
                cache_key = f"{session_id}:{actor_id}"
                if cache_key not in self._agents_cache:
                    self._agents_cache[cache_key] = self._create_agent(
                        session_id, actor_id, **credentials
                    )
                yield self._agents_cache[cache_key]
            else:
                yield self._create_agent(session_id, actor_id, **credentials)
        finally:
            self._cleanup(session_id)

    def _create_agent(
        self, session_id: str, actor_id: str, **credentials
    ) -> StrandsAgent:
        """Build a StrandsAgent with memory and tools configured."""
        session_manager = self._create_session_manager(session_id, actor_id)
        
        tools, mcp_clients = self._get_tools(**credentials)
        if mcp_clients:
            self._mcp_clients_cache[session_id] = mcp_clients
        
        strands_agent = Agent(
            model=self._model,
            system_prompt=SYSTEM_PROMPT,
            tools=tools,
        )
        
        agui_agent = StrandsAgent(
            agent=strands_agent,
            name="sidekick",
            description="An AI-powered Slack (and Cursor) companion that helps developers discover existing internal tools, avoid duplication, and seamlessly request and launch new initiatives through a lightweight, guided workflow.",
        )
        
        if session_manager:
            agui_agent._agent_kwargs["session_manager"] = session_manager
        
        return agui_agent

    def _create_session_manager(
        self, session_id: str, actor_id: str
    ) -> AgentCoreMemorySessionManager | None:
        """Create memory session manager if configured."""
        if self._use_local_cache or not self._memory_id or not self._region:
            return None
        
        config = AgentCoreMemoryConfig(
            memory_id=self._memory_id,
            session_id=session_id,
            actor_id=actor_id,
            retrieval_config={
                f"/users/{actor_id}/facts": RetrievalConfig(top_k=3, relevance_score=0.5),
                f"/users/{actor_id}/preferences": RetrievalConfig(top_k=3, relevance_score=0.5),
            },
        )
        return AgentCoreMemorySessionManager(config, self._region)

    def _get_tools(self, **credentials) -> tuple[list, list]:
        """Return tools for the agent.
        
        Returns:
            Tuple of (tools list, mcp_clients list for cleanup)
        """
        # Static tools - add your custom tools here
        static_tools = []
        # MCP tools - loaded dynamically based on credentials
        mcp_tools, mcp_clients = get_all_cloudinary_mcp_tools(
            cloudinary_url=credentials.get('cloudinary_url'),
            cloud_name=credentials.get('cloud_name'),
            oauth_token=credentials.get('oauth_token'),
            server_url=credentials.get('server_url'),
            log=self._logger
        )
        
        return [*static_tools, *mcp_tools], mcp_clients

    def _cleanup(self, session_id: str) -> None:
        """Cleanup MCP clients for the session."""
        for name, client_ctx in self._mcp_clients_cache.pop(session_id, []):
            try:
                client_ctx.__exit__(None, None, None)
            except Exception as e:
                self._logger.error(f"Error cleaning up MCP client {name}: {e}")
