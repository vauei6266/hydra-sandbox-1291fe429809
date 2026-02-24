"""Application settings loaded from environment variables."""

import os

from dotenv import load_dotenv

load_dotenv()

# Slack
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN", "")
SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET", "")

# Jira (Story 2.2)
JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "")
JIRA_USER_EMAIL = os.getenv("JIRA_USER_EMAIL", "")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "AIPO")

# Confluence (uses Jira token when CONFLUENCE_API_TOKEN not set - same Atlassian token works for both)
CONFLUENCE_BASE_URL = os.getenv("CONFLUENCE_BASE_URL", "")
CONFLUENCE_USER_EMAIL = os.getenv("CONFLUENCE_USER_EMAIL", "")
CONFLUENCE_API_TOKEN = os.getenv("CONFLUENCE_API_TOKEN", "") or os.getenv("JIRA_API_TOKEN", "")
CONFLUENCE_SPACE_KEY = os.getenv("CONFLUENCE_SPACE_KEY", "")

# Status notifications (Story 4.1) - fallback channel when reporter not found
APPROVAL_FALLBACK_CHANNEL = os.getenv("APPROVAL_FALLBACK_CHANNEL", "")

# Deduplication (Story 3.2) - min query length for strong match
DEDUP_MIN_QUERY_LENGTH = int(os.getenv("DEDUP_MIN_QUERY_LENGTH", "10"))

# Semantic rank (Story 5.5) - Bedrock model for LLM ranking
BEDROCK_MODEL_ID = os.getenv(
    "BEDROCK_MODEL_ID",
    "anthropic.claude-3-sonnet-20240229-v1:0",
)

# AgentCore memory (Story 5.6) - session/thread state via AgentCore Memory API
AGENTCORE_MEMORY_ID = os.getenv("AGENTCORE_MEMORY_ID", "")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# Status notify retry queue (Story 5.7) - SQS for failed Jira→Slack deliveries
STATUS_NOTIFY_QUEUE_URL = os.getenv("STATUS_NOTIFY_QUEUE_URL", "")
# STATUS_NOTIFY_DLQ_URL: IaC reference only; DLQ configured via SQS redrive policy
STATUS_NOTIFY_DLQ_URL = os.getenv("STATUS_NOTIFY_DLQ_URL", "")
# SQS retry config: max receive count before dead-letter (default 5)
STATUS_NOTIFY_MAX_RECEIVE_COUNT = int(os.getenv("STATUS_NOTIFY_MAX_RECEIVE_COUNT", "5"))
# Visibility timeout in seconds for backoff (default 60)
STATUS_NOTIFY_VISIBILITY_TIMEOUT = int(os.getenv("STATUS_NOTIFY_VISIBILITY_TIMEOUT", "60"))
