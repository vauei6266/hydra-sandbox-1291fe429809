"""
MCP Client Module

Provides MCP (Model Context Protocol) client creation functions.
Add your MCP client configurations here for different services.
"""

from .cloudinary import (
    get_cloudinary_asset_management_client,
    get_cloudinary_environment_config_client,
    get_cloudinary_structured_metadata_client,
    get_all_cloudinary_mcp_tools,
)

__all__ = [
    "get_cloudinary_asset_management_client",
    "get_cloudinary_environment_config_client",
    "get_cloudinary_structured_metadata_client",
    "get_all_cloudinary_mcp_tools",
]

