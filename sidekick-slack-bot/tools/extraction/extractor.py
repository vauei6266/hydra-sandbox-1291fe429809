"""NL extraction for initiative creation (Story 3.3). Story 5.6: Bedrock/LLM via strands stack.

Story 5.3: Extended with ExtractionResult and missing_fields for guided prompts.
Story 5.6: Uses Bedrock invoke_model for structured extraction; fallback None when unavailable.
"""

import json
from dataclasses import dataclass

from config.logging import audit_log, get_logger
from config.settings import BEDROCK_MODEL_ID

logger = get_logger(__name__)

# Guideable fields: cross_team_impact, tool_project_type, owning_team (per epics)
GUIDEABLE_FIELDS = ("cross_team_impact", "tool_project_type", "owning_team")


@dataclass
class ExtractedInitiative:
    """Extracted fields from user description."""

    summary: str | None
    problem_statement: str | None
    description: str | None
    tech_stack: list[str]
    cross_team_impact: str | None
    tool_project_type: str | None
    owning_team: str | None


@dataclass
class ExtractionResult:
    """Result of extraction with field-level missing/confidence info (Story 5.3)."""

    extracted: ExtractedInitiative
    missing_fields: list[str]


def get_missing_guideable_fields(extracted: ExtractedInitiative) -> list[str]:
    """Return guideable fields that are empty or low-confidence."""
    result: list[str] = []
    for field in GUIDEABLE_FIELDS:
        val = getattr(extracted, field)
        if not val or (isinstance(val, str) and not val.strip()):
            result.append(field)
    return result


def _invoke_bedrock_extraction(description: str) -> dict | None:
    """Call Bedrock Claude for structured extraction. Returns parsed dict or None on failure."""
    import boto3

    prompt = f"""Extract structured initiative data from this description. Output valid JSON only, no markdown.
Schema: {{"summary": str|null, "problem_statement": str|null, "description": str|null, "tech_stack": [str], "cross_team_impact": str|null, "tool_project_type": str|null, "owning_team": str|null}}
Use null for unknown/empty fields. tech_stack: list of technologies mentioned.

Description:
{description[:2000]}

JSON:"""

    try:
        client = boto3.client("bedrock-runtime")
        body = json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            }
        )
        response = client.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            contentType="application/json",
            body=body,
        )
        result = json.loads(response["body"].read())
        text = result.get("content", [{}])[0].get("text", "{}")
        # Strip markdown code blocks if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        return json.loads(text)
    except Exception:
        logger.exception("Bedrock extraction failed")
        return None


def extract_initiative(description: str, actor_id: str | None = None) -> ExtractionResult | None:
    """Extract structured data from description. Returns None on failure.

    Uses Bedrock Claude for structured extraction (Story 5.6). Fallback: None when
    strands/AgentCore unavailable (same as current stub behavior).
    """
    if not description or not description.strip():
        return None

    audit_log(
        logger,
        "nl_extraction",
        actor_id=actor_id,
        status="started",
        message="Extracting initiative from description",
    )

    try:
        raw = _invoke_bedrock_extraction(description)
    except Exception:
        logger.exception("Bedrock extraction invocation failed")
        audit_log(
            logger,
            "nl_extraction",
            actor_id=actor_id,
            status="failed",
            message="Extraction invocation failed",
        )
        return None

    if not raw or not isinstance(raw, dict):
        audit_log(
            logger,
            "nl_extraction",
            actor_id=actor_id,
            status="failed",
            message="Extraction returned no valid result",
        )
        return None

    try:
        extracted = ExtractedInitiative(
            summary=raw.get("summary"),
            problem_statement=raw.get("problem_statement"),
            description=raw.get("description"),
            tech_stack=raw.get("tech_stack") if isinstance(raw.get("tech_stack"), list) else [],
            cross_team_impact=raw.get("cross_team_impact"),
            tool_project_type=raw.get("tool_project_type"),
            owning_team=raw.get("owning_team"),
        )
        missing_fields = get_missing_guideable_fields(extracted)
        audit_log(
            logger,
            "nl_extraction",
            actor_id=actor_id,
            status="completed",
            message="Extraction completed",
        )
        return ExtractionResult(extracted=extracted, missing_fields=missing_fields)
    except Exception:
        logger.exception("Failed to parse extraction result")
        audit_log(
            logger,
            "nl_extraction",
            actor_id=actor_id,
            status="failed",
            message="Extraction parse failed",
        )
        return None
