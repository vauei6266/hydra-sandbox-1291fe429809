#!/usr/bin/env bash
#
# Update a Bedrock guardrail configuration and publish a new version if changed.
#
# Usage:
#   ./update_guardrail.sh <AGENT_NAME> <ENVIRONMENT>
#
# Required arguments:
#   AGENT_NAME   - Name of the agent (used to construct guardrail name)
#   ENVIRONMENT  - Environment name (e.g., staging, production)
#
# Optional environment variables:
#   REGION       - AWS region (default: us-east-1)
#
# Output:
#   On success, prints the new guardrail version number to stdout (if changed).
#   If the guardrail is unchanged, prints nothing to stdout.
#   All status messages are printed to stderr.
#
set -euo pipefail

# --- Parse Arguments ---

AGENT_NAME="${1:-}"
ENVIRONMENT="${2:-}"

if [[ -z "$AGENT_NAME" || -z "$ENVIRONMENT" ]]; then
  echo "Usage: $0 <AGENT_NAME> <ENVIRONMENT>" >&2
  echo "Optional env vars: REGION" >&2
  exit 1
fi

# --- Configuration ---

REGION="${REGION:-us-east-1}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GUARDRAIL_CONFIG_PATH="${SCRIPT_DIR}/../src/config/guardrail.json"
GUARDRAIL_NAME="${ENVIRONMENT}-${AGENT_NAME}-guardrail"

# --- Helper Functions ---

# Calculate MD5 hash (works on both Linux and macOS)
calculate_md5() {
  if command -v md5sum &>/dev/null; then
    md5sum | awk '{print $1}'
  else
    md5 -r | awk '{print $1}'
  fi
}

# --- Look Up Guardrail ---

echo "Looking up guardrail: ${GUARDRAIL_NAME}..." >&2
guardrail_list="$(
  aws bedrock list-guardrails \
    --region "$REGION" \
    --output json
)"

GUARDRAIL_ID="$(printf '%s' "$guardrail_list" | jq -r --arg name "$GUARDRAIL_NAME" '
  .guardrails
  | map(select(.name == $name))
  | .[0].id // empty
')"

if [[ -z "$GUARDRAIL_ID" ]]; then
  available_guardrails="$(printf '%s' "$guardrail_list" | jq -r '
    .guardrails | map(.name) | join(", ")
  ')"
  echo "Failed to find guardrail with name: ${GUARDRAIL_NAME} (region: ${REGION})." >&2
  if [[ -n "$available_guardrails" ]]; then
    echo "Available guardrails: ${available_guardrails}" >&2
  fi
  exit 1
fi

echo "Found guardrail ID: ${GUARDRAIL_ID}" >&2

# --- Inspect Guardrail Before Update ---

response_before="$(aws bedrock get-guardrail \
  --guardrail-identifier "$GUARDRAIL_ID" \
  --region "$REGION" \
  --output json)"

# Calculate MD5 of response (excluding updatedAt which changes on every call)
md5_response_before="$(echo "$response_before" | jq -S 'del(.updatedAt)' | calculate_md5)"

if [[ -z "$md5_response_before" ]]; then
  echo "Failed to calculate MD5 of guardrail response." >&2
  exit 1
fi

echo "MD5 of guardrail before update: ${md5_response_before}" >&2

# --- Load and Validate Configuration ---

if [[ ! -f "$GUARDRAIL_CONFIG_PATH" ]]; then
  echo "Guardrail config file not found: ${GUARDRAIL_CONFIG_PATH}" >&2
  exit 1
fi

# --- Update Guardrail ---

# Prepare the guardrail update payload (set guardrailIdentifier and name, exclude tags)
jq --arg id "$GUARDRAIL_ID" --arg name "$GUARDRAIL_NAME" \
  '. + {guardrailIdentifier: $id, name: $name} | del(.tags)' \
  "$GUARDRAIL_CONFIG_PATH" > /tmp/guardrail-update.json

echo "Updating guardrail configuration..." >&2
aws bedrock update-guardrail \
  --cli-input-json file:///tmp/guardrail-update.json \
  --region "$REGION" > /dev/null

# --- Inspect Guardrail After Update ---

response_after="$(aws bedrock get-guardrail \
  --guardrail-identifier "$GUARDRAIL_ID" \
  --region "$REGION" \
  --output json)"

md5_response_after="$(echo "$response_after" | jq -S 'del(.updatedAt)' | calculate_md5)"

if [[ -z "$md5_response_after" ]]; then
  echo "Failed to calculate MD5 of guardrail response." >&2
  exit 1
fi

echo "MD5 of guardrail after update: ${md5_response_after}" >&2

# --- Publish New Version If Changed ---

if [[ "$md5_response_after" != "$md5_response_before" ]]; then
  echo "Guardrail configuration has changed. Publishing new version..." >&2

  publish_output="$(
    aws bedrock create-guardrail-version \
      --guardrail-identifier "$GUARDRAIL_ID" \
      --region "$REGION"
  )"

  BEDROCK_GUARDRAIL_VERSION="$(printf '%s' "$publish_output" | jq -r '.version // empty')"

  if [[ -z "$BEDROCK_GUARDRAIL_VERSION" ]]; then
    echo "Failed to get guardrail version from publish response." >&2
    exit 1
  fi

  echo "Published guardrail version: ${BEDROCK_GUARDRAIL_VERSION}" >&2

  # Output the version number to stdout for the caller to capture
  echo "$BEDROCK_GUARDRAIL_VERSION"
else
  echo "Guardrail unchanged, skipping version publish." >&2
fi
