"""Confluence KB search tool - wraps ConfluenceClient.search_kb for discovery flow."""

from tools.confluence.client import ConfluenceClient

_default_client: ConfluenceClient | None = None


def _get_client() -> ConfluenceClient:
    """Return shared ConfluenceClient instance (reuses session/connection pool)."""
    global _default_client
    if _default_client is None:
        _default_client = ConfluenceClient()
    return _default_client


def _reset_client_for_tests() -> None:
    """Reset shared client. Only for tests."""
    global _default_client
    _default_client = None


def search_confluence_kb(query: str, actor_id: str | None = None) -> list[dict]:
    """Search Confluence KB by user query.

    Wraps ConfluenceClient.search_kb; returns list of dicts with title, url, excerpt.
    Uses CQL text search restricted to configured space (e.g., RDKB).
    """
    client = _get_client()
    return client.search_kb(query=query, actor_id=actor_id)
