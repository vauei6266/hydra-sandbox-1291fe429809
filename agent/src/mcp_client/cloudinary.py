"""
MCP Client Configuration

This module provides MCP (Model Context Protocol) client creation functions
for connecting to Cloudinary's remote MCP servers.

Cloudinary MCP Servers Documentation:
https://github.com/cloudinary/mcp-servers

Available MCP Servers:
- Asset Management: Upload, manage, and transform media assets
- Environment Config: Configure upload presets and transformations
- Structured Metadata: Manage metadata fields and validation
- Analysis: AI-powered content analysis and moderation
- MediaFlows: Workflow automations for images and videos

Authentication Methods (in order of precedence):
    1. OAuth Token: Pass oauth_token parameter (for console/OAuth2 authentication)
       - Sent as 'cloudinary-oauth-token' header to MCP servers
    
    2. Cloudinary URL: Pass cloudinary_url or set CLOUDINARY_URL env var
       - Format: cloudinary://api_key:api_secret@cloud_name
    
    3. Individual credentials: Pass cloud_name, api_key, api_secret
       - Or set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET env vars

Additional Headers:
    - server_url: Optional custom Cloudinary server URL (sent as 'cloudinary-server-url')
"""

import os
import logging
from contextlib import nullcontext
from types import SimpleNamespace
from urllib.parse import urlparse

from mcp.client.sse import sse_client
from strands.tools.mcp.mcp_client import MCPClient

logger = logging.getLogger(__name__)

# Cloudinary Remote MCP Server URLs
# See: https://github.com/cloudinary/mcp-servers
MCP_SERVERS = {
    "asset_management": {
        "url": "https://asset-management.mcp.cloudinary.com/sse",
        "description": "Upload, manage, and transform media assets",
    },
    "environment_config": {
        "url": "https://environment-config.mcp.cloudinary.com/sse",
        "description": "Configure upload presets and transformations",
    },
    "structured_metadata": {
        "url": "https://structured-metadata.mcp.cloudinary.com/sse",
        "description": "Manage metadata fields and validation",
    },
    # Disabled - requires additional account permissions or OAuth2
    # "analysis": {
    #     "url": "https://analysis.mcp.cloudinary.com/sse",
    #     "description": "AI-powered content analysis and moderation",
    # },
    # "mediaflows": {
    #     "url": "https://mediaflows.mcp.cloudinary.com/v2/mcp",
    #     "description": "Workflow automations for images and videos",
    #     "uses_different_headers": True,  # MediaFlows uses cld-* headers
    # },
}

def _get_cloudinary_credentials(
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None,
    for_mediaflows: bool = False
) -> dict | None:
    """
    Get Cloudinary credentials from provided parameters or environment variables.
    
    Supports three authentication methods (in order of precedence):
    1. OAuth token: cloudinary-oauth-token (for console/OAuth2 authentication)
    2. CLOUDINARY_URL: cloudinary://api_key:api_secret@cloud_name
    3. Individual variables: cloud_name, api_key, api_secret
    
    Additionally, cloudinary-server-url can be passed to specify a custom server URL.
    
    Args:
        cloudinary_url: Optional Cloudinary URL (takes precedence over individual vars)
        cloud_name: Optional cloud name (used with api_key and api_secret)
        api_key: Optional API key
        api_secret: Optional API secret
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
        for_mediaflows: If True, returns headers in MediaFlows format (cld-* headers)
    
    Returns:
        Dict with credentials or None if not configured
    """
    # Helper to add server_url to headers if provided
    def _add_server_url(headers: dict) -> dict:
        if server_url:
            headers["cloudinary-server-url"] = server_url
        return headers

    # Check for OAuth token first (highest precedence for authentication)
    if oauth_token:
        logger.info("Using OAuth token for Cloudinary authentication")
        headers = {"cloudinary-oauth-token": oauth_token}
        if cloud_name:
            headers["cloudinary-cloud-name"] = cloud_name
        return _add_server_url(headers)
    
    # Use provided URL first, then fall back to environment variable
    url = cloudinary_url or os.getenv("CLOUDINARY_URL")
    
    if url:
        if for_mediaflows:
            # MediaFlows needs individual headers, parse the URL
            # Format: cloudinary://api_key:api_secret@cloud_name
            try:
                parsed = urlparse(url)
                if parsed.scheme == "cloudinary" and parsed.username and parsed.password and parsed.hostname:
                    return _add_server_url({
                        "cld-cloud-name": parsed.hostname,
                        "cld-api-key": parsed.username,
                        "cld-secret": parsed.password,
                    })
            except Exception:
                pass
            # Fallback to individual credentials
        else:
            return _add_server_url({"cloudinary-url": url})
    
    # Use provided individual credentials, or fall back to environment variables
    cld_name = cloud_name or os.getenv("CLOUDINARY_CLOUD_NAME")
    cld_key = api_key or os.getenv("CLOUDINARY_API_KEY")
    cld_secret = api_secret or os.getenv("CLOUDINARY_API_SECRET")
    
    # Also try parsing from URL if individual vars not set
    if not (cld_name and cld_key and cld_secret) and url:
        try:
            parsed = urlparse(url)
            if parsed.scheme == "cloudinary":
                cld_name = cld_name or parsed.hostname
                cld_key = cld_key or parsed.username
                cld_secret = cld_secret or parsed.password
        except Exception:
            pass
    
    if cld_name and cld_key and cld_secret:
        if for_mediaflows:
            return _add_server_url({
                "cld-cloud-name": cld_name,
                "cld-api-key": cld_key,
                "cld-secret": cld_secret,
            })
        return _add_server_url({
            "cloudinary-cloud-name": cld_name,
            "cloudinary-api-key": cld_key,
            "cloudinary-api-secret": cld_secret,
        })
    
    return None


def _create_mcp_client(
    server_name: str,
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None
) -> MCPClient:
    """
    Create an MCP client for a specific Cloudinary server.
    
    Args:
        server_name: One of: asset_management, environment_config, 
                     structured_metadata, analysis, mediaflows
        cloudinary_url: Optional Cloudinary URL (takes precedence over env vars)
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
    
    Returns:
        Context manager that yields an MCP client or null client
    """
    if server_name not in MCP_SERVERS:
        logger.error(f"Unknown MCP server: {server_name}")
        return nullcontext(SimpleNamespace(list_tools_sync=lambda: []))
    
    server_config = MCP_SERVERS[server_name]
    url = server_config["url"]
    is_mediaflows = server_config.get("uses_different_headers", False)
    
    # If you need to skip MCP for a specific reason, set SKIP_MCP=1
    if os.getenv("SKIP_MCP") == "1":
        logger.info(f"SKIP_MCP=1, skipping {server_name} MCP client")
        return nullcontext(SimpleNamespace(list_tools_sync=lambda: []))
    
    # Get credentials from provided URL or environment
    credentials = _get_cloudinary_credentials(
        cloudinary_url=cloudinary_url,
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        oauth_token=oauth_token,
        server_url=server_url,
        for_mediaflows=is_mediaflows
    )
    if not credentials:
        logger.warning(
            f"Cloudinary credentials not configured for {server_name}. "
            "Provide cloudinary_url in payload or set CLOUDINARY_URL environment variable."
        )
        return nullcontext(SimpleNamespace(list_tools_sync=lambda: []))
    
    try:
        logger.info(f"Connecting to Cloudinary {server_name} MCP: {url}")
        return MCPClient(
            lambda url=url, credentials=credentials: sse_client(
                url=url,
                headers=credentials,
            )
        )
    except Exception as e:
        logger.error(f"Failed to create {server_name} MCP client: {e}")
        return nullcontext(SimpleNamespace(list_tools_sync=lambda: []))


def get_cloudinary_asset_management_client(
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None
):
    """
    Get Cloudinary Asset Management MCP client.
    
    Capabilities:
    - Upload and manage media assets (images, videos, raw files)
    - Search and organize assets with advanced filtering
    - Handle asset operations and transformations
    - Manage folders, tags, and asset relationships
    - Generate archives and download links
    
    Args:
        cloudinary_url: Optional Cloudinary URL (takes precedence over env vars)
        cloud_name: Optional cloud name (used with api_key and api_secret)
        api_key: Optional API key
        api_secret: Optional API secret
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
    
    Returns:
        Context manager that yields an MCP client
    """
    return _create_mcp_client("asset_management", cloudinary_url, cloud_name, api_key, api_secret, oauth_token, server_url)


def get_cloudinary_environment_config_client(
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None
):
    """
    Get Cloudinary Environment Config MCP client.
    
    Capabilities:
    - Configure upload presets and transformation settings
    - Manage streaming profiles and webhook notifications
    - Set up upload mappings
    
    Args:
        cloudinary_url: Optional Cloudinary URL (takes precedence over env vars)
        cloud_name: Optional cloud name (used with api_key and api_secret)
        api_key: Optional API key
        api_secret: Optional API secret
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
    
    Returns:
        Context manager that yields an MCP client
    """
    return _create_mcp_client("environment_config", cloudinary_url, cloud_name, api_key, api_secret, oauth_token, server_url)


def get_cloudinary_structured_metadata_client(
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None
):
    """
    Get Cloudinary Structured Metadata MCP client.
    
    Capabilities:
    - Create and manage structured metadata fields
    - Configure conditional metadata rules and validation
    - Organize and search metadata configurations
    - Handle metadata field relationships and ordering
    
    Args:
        cloudinary_url: Optional Cloudinary URL (takes precedence over env vars)
        cloud_name: Optional cloud name (used with api_key and api_secret)
        api_key: Optional API key
        api_secret: Optional API secret
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
    
    Returns:
        Context manager that yields an MCP client
    """
    return _create_mcp_client("structured_metadata", cloudinary_url, cloud_name, api_key, api_secret, oauth_token, server_url)


# Disabled - requires additional account permissions or OAuth2
# def get_cloudinary_analysis_client():
#     """
#     Get Cloudinary Analysis MCP client.
#     
#     Capabilities:
#     - AI-powered content analysis including tagging, moderation, and captioning
#     - Object detection and recognition with multiple AI models
#     - Image quality analysis and watermark detection
#     - Content moderation and safety analysis
#     - Fashion, text, and anatomy detection capabilities
#     
#     Returns:
#         Context manager that yields an MCP client
#     """
#     return _create_mcp_client("analysis")


# def get_cloudinary_mediaflows_client():
#     """
#     Get Cloudinary MediaFlows MCP client.
#     
#     Capabilities:
#     - Build and manage workflow automations using natural language
#     - Query existing PowerFlow automations in your environment
#     - Create conditional logic based on metadata, tags, and asset properties
#     - Automate asset moderation, approval, and notification workflows
#     - Debug and understand existing automation configurations
#     
#     Returns:
#         Context manager that yields an MCP client
#     """
#     return _create_mcp_client("mediaflows")


def get_all_cloudinary_mcp_tools(
    cloudinary_url: str | None = None,
    cloud_name: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    oauth_token: str | None = None,
    server_url: str | None = None,
    log=None
):
    """
    Connect to all Cloudinary MCP servers and collect their tools.
    
    This is a convenience function that connects to all available
    Cloudinary MCP servers and returns a combined list of tools.
    
    Args:
        cloudinary_url: Cloudinary URL from the caller (e.g., from request header).
                        Takes precedence over environment variables.
        cloud_name: Optional cloud name (used with api_key and api_secret)
        api_key: Optional API key
        api_secret: Optional API secret
        oauth_token: Optional OAuth token (alternative to api_key/api_secret)
        server_url: Optional custom Cloudinary server URL
        log: Optional logger for status messages
    
    Returns:
        Tuple of (list of tools, list of active client contexts)
        
    Note:
        The caller is responsible for keeping the client contexts alive
        for the duration of tool usage.
    """
    all_tools = []
    active_clients = []
    
    clients = [
        ("Asset Management", get_cloudinary_asset_management_client),
        ("Environment Config", get_cloudinary_environment_config_client),
        ("Structured Metadata", get_cloudinary_structured_metadata_client),
        # Disabled - requires additional account permissions or OAuth2
        # ("Analysis", get_cloudinary_analysis_client),
        # ("MediaFlows", get_cloudinary_mediaflows_client),
    ]
    
    for name, client_fn in clients:
        try:
            client_ctx = client_fn(
                cloudinary_url=cloudinary_url,
                cloud_name=cloud_name,
                api_key=api_key,
                api_secret=api_secret,
                oauth_token=oauth_token,
                server_url=server_url
            )
            client = client_ctx.__enter__()
            tools = client.list_tools_sync()
            
            if tools:
                if log:
                    log.info(f"Loaded {len(tools)} tools from Cloudinary {name} MCP")
                all_tools.extend(tools)
                active_clients.append((name, client_ctx))
            else:
                # No tools loaded, exit the context
                client_ctx.__exit__(None, None, None)
                if log:
                    log.warning(f"No tools loaded from Cloudinary {name} MCP")
        except Exception as e:
            if log:
                log.error(f"Failed to connect to Cloudinary {name} MCP: {e}")
    
    return all_tools, active_clients
