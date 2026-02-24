"""Confluence client package - exports ConfluenceClient and search_confluence_kb (Story 2.3)."""

from tools.confluence.client import ConfluenceClient
from tools.confluence.search_kb import search_confluence_kb

__all__ = ["ConfluenceClient", "search_confluence_kb"]
