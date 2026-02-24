#!/usr/bin/env bash
set -euo pipefail

# Parse required arguments: VERSION, AGENT_NAME, and ENVIRONMENT
VERSION="${1:-}"
AGENT_NAME="${2:-}"
ENVIRONMENT="${3:-}"
if [[ -z "$VERSION" || -z "$AGENT_NAME" || -z "$ENVIRONMENT" ]]; then
  echo "Usage: $0 <VERSION> <AGENT_NAME> <ENVIRONMENT>" >&2
  echo "Optional env vars: AGENT_RUNTIME_ID, REGION, IMAGE_REPO, ENDPOINTS" >&2
  exit 1
fi

# Set optional environment variables with defaults
AGENT_RUNTIME_ID="${AGENT_RUNTIME_ID:-}"
REGION="${REGION:-us-east-1}"
ENDPOINTS="${ENDPOINTS:-DEFAULT}"

# Resolve the script directory to locate other scripts
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Look up the agent runtime ID by name if not provided
if [[ -z "$AGENT_RUNTIME_ID" ]]; then
  runtime_list="$(
    aws bedrock-agentcore-control list-agent-runtimes \
      --region "$REGION" \
      --output json
  )"
  # Extract the runtime ID matching the given agent name
  if [[ "$ENVIRONMENT" == "production" ]]; then
    AGENT_RUNTIME_NAME="${AGENT_NAME}"
  else
    AGENT_RUNTIME_NAME="${AGENT_NAME}_${ENVIRONMENT}"
  fi
  AGENT_RUNTIME_ID="$(printf '%s' "$runtime_list" | jq -r --arg name "$AGENT_RUNTIME_NAME" '
    (.agentRuntimeSummaries // .agentRuntimes // [])
    | map(select((.agentRuntimeName // .name // .agentName // "") == $name))
    | .[0].agentRuntimeId // empty
  ')"
  # Exit with error if no matching runtime found
  if [[ -z "$AGENT_RUNTIME_ID" ]]; then
    available_names="$(printf '%s' "$runtime_list" | jq -r '
      (.agentRuntimeSummaries // .agentRuntimes // [])
      | map(.agentRuntimeName // .name // .agentName // empty)
      | map(select(. != "")) | unique | join(", ")
    ')"
    echo "Failed to find agent runtime with name: ${AGENT_RUNTIME_NAME} (region: ${REGION})." >&2
    if [[ -n "$available_names" ]]; then
      echo "Available runtime names: ${available_names}" >&2
    fi
    exit 1
  fi
fi

# Fetch the ECR repository URI if not provided
if [[ -z "${IMAGE_REPO:-}" ]]; then
  IMAGE_REPO="$(
    aws ecr describe-repositories \
      --repository-names sidekick \
      --region "$REGION" \
      --query 'repositories[0].repositoryUri' \
      --output text
  )"
fi

# Construct the full image URI with version tag
IMAGE_URI="${IMAGE_REPO}:${VERSION}"

# --- Update Guardrail ---

# Update guardrail and capture the new version (if changed)
# The update_guardrail.sh script outputs the version number to stdout if a new version was published
BEDROCK_GUARDRAIL_VERSION="$(REGION="$REGION" "${SCRIPT_DIR}/update_guardrail.sh" "$AGENT_NAME" "$ENVIRONMENT")"

# Fetch current runtime config and extract fields needed for update
aws bedrock-agentcore-control get-agent-runtime \
  --agent-runtime-id "$AGENT_RUNTIME_ID" \
  --region "$REGION" \
  | jq '{
      agentRuntimeId,
      agentRuntimeArtifact,
      roleArn,
      networkConfiguration,
      description,
      authorizerConfiguration,
      requestHeaderConfiguration,
      protocolConfiguration,
      lifecycleConfiguration,
      environmentVariables
    } | del(..|nulls)' > /tmp/agent-runtime-update.json

# Update the container image URI in the config
jq --arg uri "$IMAGE_URI" \
  '.agentRuntimeArtifact.containerConfiguration.containerUri = $uri' \
  /tmp/agent-runtime-update.json > /tmp/agent-runtime-update.json.tmp
mv /tmp/agent-runtime-update.json.tmp /tmp/agent-runtime-update.json

# Ensure request header allowlist is set so custom headers (e.g. Cloudinary-Url) are forwarded to the agent.
# Without this, context.request_headers in the agent will not receive X-Amzn-Bedrock-AgentCore-Runtime-Custom-* headers.
REQUIRED_HEADERS='["X-Amzn-Bedrock-AgentCore-Runtime-Custom-Cloudinary-Url","X-Amzn-Bedrock-AgentCore-Runtime-Custom-Cloud-Name","X-Amzn-Bedrock-AgentCore-Runtime-Custom-Console-Token","X-Amzn-Bedrock-AgentCore-Runtime-Custom-Server-Url", "X-Amzn-Bedrock-AgentCore-Runtime-Custom-Request-Id"]'
jq --argjson required "$REQUIRED_HEADERS" '
  ((.requestHeaderConfiguration // {}).requestHeaderAllowlist // []) as $existing
  | .requestHeaderConfiguration = { requestHeaderAllowlist: ($existing + $required | unique) }
' /tmp/agent-runtime-update.json > /tmp/agent-runtime-update.json.tmp
mv /tmp/agent-runtime-update.json.tmp /tmp/agent-runtime-update.json

# Add the BEDROCK_GUARDRAIL_VERSION environment variable to the runtime config (if a new version was published)
if [[ -n "${BEDROCK_GUARDRAIL_VERSION:-}" ]]; then
  jq --arg version "$BEDROCK_GUARDRAIL_VERSION" \
    '.environmentVariables.BEDROCK_GUARDRAIL_VERSION = $version' \
    /tmp/agent-runtime-update.json > /tmp/agent-runtime-update.json.tmp
  mv /tmp/agent-runtime-update.json.tmp /tmp/agent-runtime-update.json
fi

# Submit the runtime update request
update_output="$(aws bedrock-agentcore-control update-agent-runtime \
  --cli-input-json file:///tmp/agent-runtime-update.json \
  --region "$REGION")"

# Extract the new runtime version from the update response
runtime_version="$(printf '%s' "$update_output" | jq -r '.agentRuntimeVersion // empty')"
if [[ -z "$runtime_version" ]]; then
  echo "Failed to detect agentRuntimeVersion from update response." >&2
  exit 1
fi

# Poll until the runtime reaches READY status (up to 10 minutes)
echo "Waiting for agent runtime version $runtime_version to be READY..."
for _ in $(seq 1 60); do
  status="$(
    aws bedrock-agentcore-control get-agent-runtime \
      --agent-runtime-id "$AGENT_RUNTIME_ID" \
      --region "$REGION" \
      | jq -r '.status // empty'
  )"
  if [[ "$status" == "READY" ]]; then
    break
  fi
  sleep 10
done

# Exit with error if runtime did not become ready in time
if [[ "$status" != "READY" ]]; then
  echo "Timed out waiting for runtime version $runtime_version to be READY (status: ${status:-unknown})." >&2
  exit 1
fi

# Update each specified endpoint to use the new runtime version
IFS=',' read -r -a endpoint_list <<< "$ENDPOINTS"
for endpoint_name in "${endpoint_list[@]}"; do
  endpoint_name="$(printf '%s' "$endpoint_name" | xargs)"
  if [[ -z "$endpoint_name" ]]; then
    continue
  fi
  # Skip DEFAULT endpoint as it's managed automatically
  if [[ "$endpoint_name" == "DEFAULT" ]]; then
    echo "Skipping DEFAULT endpoint: managed automatically by update-agent-runtime."
    continue
  fi
  aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --agent-runtime-id "$AGENT_RUNTIME_ID" \
    --endpoint-name "$endpoint_name" \
    --agent-runtime-version "$runtime_version" \
    --region "$REGION"
done
