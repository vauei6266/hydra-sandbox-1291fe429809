"""Jira initiatives search tool - wraps JiraClient.search_initiatives for discovery flow."""

from tools.jira.client import JiraClient

_default_client: JiraClient | None = None


def _get_client() -> JiraClient:
    """Return shared JiraClient instance (reuses session/connection pool)."""
    global _default_client
    if _default_client is None:
        _default_client = JiraClient()
    return _default_client


def _reset_client_for_tests() -> None:
    """Reset shared client. Only for tests."""
    global _default_client
    _default_client = None


def search_jira_initiatives(query: str, actor_id: str | None = None) -> list[dict]:
    """Search Jira AIPO initiatives by user query.

    Wraps JiraClient.search_initiatives; returns list of dicts with key, summary, status, url.
    Uses JQL text search with ORDER BY rank for relevance ordering.
    """
    client = _get_client()
    return client.search_initiatives(query=query, actor_id=actor_id)
