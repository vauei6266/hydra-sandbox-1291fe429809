import logging
import uuid

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from ag_ui.core.types import RunAgentInput

from agent_builder import AgentBuilder


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
agent_builder = AgentBuilder(logger=logger)
app = BedrockAgentCoreApp()

@app.entrypoint
async def agent_invocation(payload, context):
    session_id = payload.get("threadId") or str(uuid.uuid4())
    payload["threadId"] = session_id
    # Extract MCP credentials from headers
    headers = getattr(context, "request_headers", {}) or {}
    headers_lower = {k.lower(): v for k, v in headers.items()}
    
    credentials = {
        'cloudinary_url': headers_lower.get("x-amzn-bedrock-agentcore-runtime-custom-cloudinary-url"),
        'cloud_name': headers_lower.get("x-amzn-bedrock-agentcore-runtime-custom-cloud-name"),
        'oauth_token': headers_lower.get("x-amzn-bedrock-agentcore-runtime-custom-console-token"),
        'server_url': headers_lower.get("x-amzn-bedrock-agentcore-runtime-custom-server-url"),
    }
    
    with agent_builder.get_agent(session_id, **credentials) as agent:
        async for event in agent.run(RunAgentInput(**payload)):
            yield event.model_dump(by_alias=True, exclude_none=True)


if __name__ == "__main__":
    app.run()
