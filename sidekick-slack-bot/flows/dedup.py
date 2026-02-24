"""Deduplication logic for New Initiative flow (Story 3.2).

Similarity heuristic: use top-ranked Jira result as strong match when query
is sufficiently specific (non-empty, >= DEDUP_MIN_QUERY_LENGTH chars).
MVP: no embeddings/TF-IDF; Jira rank as proxy per architecture.
"""

from config.settings import DEDUP_MIN_QUERY_LENGTH


def get_strong_match(description: str, results: list[dict]) -> dict | None:
    """Return top result as strong match if description is sufficiently specific.

    Strong match = top result above threshold. Threshold: query length.
    If no strong match, returns None (flow proceeds to ticket creation).

    Args:
        description: User's initiative description text.
        results: List of dicts from JiraClient.search_initiatives (key, summary, status, url).

    Returns:
        First result dict if strong match, else None.
    """
    if not results:
        return None
    if not description or len(description.strip()) < DEDUP_MIN_QUERY_LENGTH:
        return None
    return results[0]
