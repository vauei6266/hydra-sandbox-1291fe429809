"""
Green stack standards - KB links, snippets (configurable assets).
Story 4.2: populate with standards links for approval notification.
Story 5.2: load from env vars or SSM; fallback to placeholders for local dev.

Production: Replace example.com URLs with actual KB URLs via env vars.
"""

import json
import os
import re

from dotenv import load_dotenv

from config.logging import get_logger

load_dotenv()
logger = get_logger(__name__)

# Default placeholders for local dev when env vars unset
_DEFAULT_GREEN_STACK: dict[str, str] = {
    "Green stack": "https://example.com/kb/green-stack",
    "View standards": "https://example.com/kb/standards",
}

_DEFAULT_KB_REFERENCES: list[str] = []


def _sanitize_env_key(label: str) -> str:
    """Convert dict key to env var suffix: 'Green stack' -> 'GREEN_STACK', 'View standards' -> 'VIEW_STANDARDS'."""
    # Replace spaces/special chars with underscore, uppercase
    s = re.sub(r"[^a-zA-Z0-9]+", "_", label).strip("_").upper()
    return s or "DEFAULT"


def _load_green_stack_from_env() -> dict[str, str]:
    """Load GREEN_STACK from env: GREEN_STACK_JSON (preferred) or GREEN_STACK_<KEY> per entry."""
    json_val = os.getenv("GREEN_STACK_JSON", "").strip()
    if json_val:
        try:
            data = json.loads(json_val)
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items() if v}
        except json.JSONDecodeError as e:
            logger.warning("GREEN_STACK_JSON invalid, using per-key env or defaults", error=str(e))

    result: dict[str, str] = {}
    for label, default_url in _DEFAULT_GREEN_STACK.items():
        key = _sanitize_env_key(label)
        env_var = f"GREEN_STACK_{key}"
        val = os.getenv(env_var, "").strip()
        if val:
            result[label] = val
        else:
            result[label] = default_url
    return result


def _load_kb_references_from_env() -> list[str]:
    """Load KB_REFERENCES from env: comma-separated or JSON list."""
    val = os.getenv("KB_REFERENCES", "").strip()
    if not val:
        json_val = os.getenv("KB_REFERENCES_JSON", "").strip()
        if json_val:
            try:
                data = json.loads(json_val)
                if isinstance(data, list):
                    return [str(u) for u in data if u]
            except json.JSONDecodeError as e:
                logger.warning("KB_REFERENCES_JSON invalid, using defaults", error=str(e))
        return list(_DEFAULT_KB_REFERENCES)

    if val.startswith("["):
        try:
            data = json.loads(val)
            if isinstance(data, list):
                return [str(u) for u in data if u]
        except json.JSONDecodeError as e:
            logger.warning("KB_REFERENCES (JSON) invalid, using comma-separated parse", error=str(e))

    return [u.strip() for u in val.split(",") if u.strip()]


# Green stack / standards links for approval notification (AC #2).
# Key: display label, Value: URL. Configure with actual KB URLs for your environment.
GREEN_STACK: dict[str, str] = _load_green_stack_from_env()

# Default KB references for approval notification when ticket has none (AC #2).
# Add Confluence/KB URLs; ticket description links are extracted when available.
KB_REFERENCES: list[str] = _load_kb_references_from_env()
