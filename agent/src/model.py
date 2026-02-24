import logging
import os

from strands.models import BedrockModel

logger = logging.getLogger(__name__)

# Uses global inference profile for Claude Sonnet 4.5 model
# https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html
MODEL_ID = "global.anthropic.claude-sonnet-4-5-20250929-v1:0"

# Guardrails configuration
# Set these environment variables to enable Bedrock Guardrails:
#   BEDROCK_GUARDRAIL_ID      - Your guardrail ID from Terraform output
#   BEDROCK_GUARDRAIL_VERSION - Guardrail version (default: "DRAFT")
#   BEDROCK_GUARDRAIL_TRACE   - Enable trace for debugging (default: "disabled")
GUARDRAIL_ID = os.environ.get("BEDROCK_GUARDRAIL_ID")
GUARDRAIL_VERSION = os.environ.get("BEDROCK_GUARDRAIL_VERSION", "DRAFT")
GUARDRAIL_TRACE = os.environ.get("BEDROCK_GUARDRAIL_TRACE", "disabled")


def load_model() -> BedrockModel:
    """
    Get Bedrock model client with optional guardrails.

    Uses IAM authentication via the execution role.

    Guardrails enforce:
    - Content safety (hate, violence, profanity filtering)
    - PII protection (blocks/anonymizes sensitive data)
    - Topic control (prevents off-topic discussions)
    - Prompt attack protection

    Configure via environment variables:
    - BEDROCK_GUARDRAIL_ID: Guardrail ID from Terraform (required for production)
    - BEDROCK_GUARDRAIL_VERSION: Guardrail version (default: "DRAFT")
    - BEDROCK_GUARDRAIL_TRACE: Enable trace for debugging (default: "disabled")
    """
    model_kwargs = {"model_id": MODEL_ID}

    if GUARDRAIL_ID:
        model_kwargs.update(
            {
                "guardrail_id": GUARDRAIL_ID,
                "guardrail_version": GUARDRAIL_VERSION,
                "guardrail_trace": GUARDRAIL_TRACE,
            }
        )
        logger.info(
            f"Guardrails enabled: id={GUARDRAIL_ID}, version={GUARDRAIL_VERSION}"
        )
    else:
        logger.warning(
            "BEDROCK_GUARDRAIL_ID not set. Running without guardrails. "
            "This is acceptable for local development but NOT for production."
        )

    return BedrockModel(**model_kwargs)
