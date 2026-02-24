"""Semantic rank tool (Story 5.5) — LLM ranks discovery results by relevance.

Uses Bedrock Claude to rank Jira initiatives and Confluence KB pages by relevance
to the user query. Assigns labels: existing_solution, partial_overlap, no_known_solution.
"""

import json
from collections import defaultdict

from config.logging import audit_log, get_logger
from config.settings import BEDROCK_MODEL_ID

logger = get_logger(__name__)

LABEL_EXISTING = "existing_solution"
LABEL_PARTIAL = "partial_overlap"
LABEL_NONE = "no_known_solution"

VALID_LABELS = frozenset({LABEL_EXISTING, LABEL_PARTIAL, LABEL_NONE})

# Input size limits to avoid token overflow and timeouts (Story 5.5 code review)
MAX_INITIATIVES_FOR_RANK = 20
MAX_KB_PAGES_FOR_RANK = 10


def _invoke_bedrock(query: str, initiatives: list[dict], kb_pages: list[dict]) -> str:
    """Call Bedrock Claude with prompt; return raw JSON text from response.

    Raises on any Bedrock/network error.
    """
    import boto3

    client = boto3.client("bedrock-runtime")

    # Serialize results for prompt
    init_lines = []
    for i in initiatives:
        init_lines.append(f"- {i.get('key', '')}: {i.get('summary', '')}")
    kb_lines = []
    for k in kb_pages:
        kb_lines.append(f"- {k.get('title', '')}: {k.get('excerpt', '')}")

    prompt = f"""You rank discovery results by relevance to the user query.
Output JSON only: [{{"id": "AIPO-123", "label": "existing_solution", "rank": 1}}, ...]
Labels: existing_solution (direct match), partial_overlap (related), no_known_solution (weak match).
Use initiative key for id (e.g. AIPO-123), use KB page title for id.

User query: {query}

Initiatives:
{chr(10).join(init_lines) or "(none)"}

KB pages:
{chr(10).join(kb_lines) or "(none)"}

JSON array:"""

    body = json.dumps(
        {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2048,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
        }
    )

    response = client.invoke_model(
        modelId=BEDROCK_MODEL_ID,
        contentType="application/json",
        body=body,
    )
    result = json.loads(response["body"].read())
    text = result.get("content", [{}])[0].get("text", "[]")
    return text


def rank_discovery_results(
    query: str,
    initiatives: list[dict],
    kb_pages: list[dict],
    actor_id: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """Rank initiatives and kb_pages by relevance; attach label per item.

    Returns (ranked_initiatives, ranked_kb_pages) with label field on each.
    On Bedrock error: returns inputs unchanged (no labels).
    """
    if not initiatives and not kb_pages:
        return [], []

    # Truncate to avoid token overflow and timeouts; keep originals for fallback
    initiatives_truncated = initiatives[:MAX_INITIATIVES_FOR_RANK]
    kb_pages_truncated = kb_pages[:MAX_KB_PAGES_FOR_RANK]

    audit_log(
        logger,
        "semantic_rank",
        actor_id=actor_id,
        status="started",
        message="Semantic rank started",
        query=query,
    )

    try:
        raw_json = _invoke_bedrock(query, initiatives_truncated, kb_pages_truncated)
        items = json.loads(raw_json)
        if not isinstance(items, list):
            raise ValueError("Expected JSON array")

        # Build lookup: key/title -> list of items (handles duplicates)
        init_by_key: dict[str, list[dict]] = defaultdict(list)
        for i in initiatives_truncated:
            if i.get("key"):
                init_by_key[i["key"]].append(i)
        kb_by_title: dict[str, list[dict]] = defaultdict(list)
        for k in kb_pages_truncated:
            if k.get("title"):
                kb_by_title[k["title"]].append(k)

        ranked_init: list[dict] = []
        ranked_kb: list[dict] = []

        for entry in items:
            if not isinstance(entry, dict):
                continue
            eid = entry.get("id", "")
            label = entry.get("label", LABEL_NONE)
            if label not in VALID_LABELS:
                label = LABEL_NONE
            rank = entry.get("rank", 999)

            if eid in init_by_key and init_by_key[eid]:
                item = dict(init_by_key[eid].pop(0))
                item["label"] = label
                item["_rank"] = rank
                ranked_init.append(item)
            elif eid in kb_by_title and kb_by_title[eid]:
                item = dict(kb_by_title[eid].pop(0))
                item["label"] = label
                item["_rank"] = rank
                ranked_kb.append(item)

        # Sort by rank
        ranked_init.sort(key=lambda x: x.get("_rank", 999))
        ranked_kb.sort(key=lambda x: x.get("_rank", 999))

        # Remove internal _rank
        for r in ranked_init:
            r.pop("_rank", None)
        for r in ranked_kb:
            r.pop("_rank", None)

        # Include any items LLM didn't return (append with no_known_solution)
        for remaining_items in init_by_key.values():
            for item in remaining_items:
                ranked_init.append({**item, "label": LABEL_NONE})
        for remaining_items in kb_by_title.values():
            for item in remaining_items:
                ranked_kb.append({**item, "label": LABEL_NONE})

        audit_log(
            logger,
            "semantic_rank",
            actor_id=actor_id,
            status="completed",
            message="Semantic rank completed",
            query=query,
        )
        return ranked_init, ranked_kb

    except Exception:
        logger.exception("Semantic rank failed; passing through raw results")
        audit_log(
            logger,
            "semantic_rank",
            actor_id=actor_id,
            status="failed",
            message="Semantic rank failed, fallback to raw results",
            query=query,
        )
        return initiatives, kb_pages
