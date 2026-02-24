"""Slack → Jira user mapping (Story 5.1).

Resolves Slack user_id to Jira accountId for reporter field.
Reuses pattern from status_notify._lookup_slack_user_by_email (Jira→Slack); reverse direction.
"""

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from tools.jira.client import JiraClient

logger = get_logger(__name__)


def resolve_slack_user_to_jira_account_id(
    slack_client: WebClient,
    user_id: str,
    jira_client: JiraClient | None = None,
) -> str | None:
    """Resolve Slack user_id to Jira accountId for reporter field.

    Flow: Slack users.info(user_id) → email → Jira user_find_by_user_string(query=email) → accountId.

    Returns None if mapping fails (users.info fails, email missing, or Jira user not found).
    Does NOT raise; logs failure.

    Args:
        slack_client: Slack WebClient for users.info
        user_id: Slack user ID (e.g. U12345)
        jira_client: Optional JiraClient; creates one if not provided

    Returns:
        Jira accountId string or None
    """
    if not slack_client or not user_id:
        return None

    # 1) Slack users.info → email
    try:
        resp = slack_client.users_info(user=user_id)
        if not resp.get("ok") or not isinstance(resp.get("user"), dict):
            return None
        user = resp["user"]
        profile = user.get("profile") or {}
        email = profile.get("email") or ""
        if not email or not str(email).strip():
            logger.warning("Slack user has no email", user_id=user_id)
            audit_log(
                logger,
                "ticket_create",
                actor_id=user_id,
                status="reporter_mapping_failed",
                message="No email in Slack profile",
            )
            return None
    except Exception:
        logger.warning("Slack users.info failed", user_id=user_id, exc_info=True)
        audit_log(logger, "ticket_create", actor_id=user_id, status="reporter_mapping_failed", message="users.info failed")
        return None

    # 2) Jira user search by email
    jira = jira_client or JiraClient()
    try:
        result = jira.user_find_by_user_string(query=email.strip())
        if isinstance(result, str):
            # atlassian returns error message as string in some failure cases
            logger.warning("Jira user search returned error", email=email, result=result)
            audit_log(
                logger, "ticket_create", actor_id=user_id, status="reporter_mapping_failed", message="Jira user not found"
            )
            return None
        user_list = result if isinstance(result, list) else []
        if not user_list:
            logger.warning("Jira user not found for email", email=email)
            audit_log(
                logger, "ticket_create", actor_id=user_id, status="reporter_mapping_failed", message="Jira user not found"
            )
            return None
        first = user_list[0] if (user_list and isinstance(user_list[0], dict)) else {}
        account_id = (first.get("accountId") or "").strip() if first else ""
        if account_id:
            audit_log(
                logger,
                "ticket_create",
                actor_id=user_id,
                status="reporter_mapped",
                message=f"Reporter mapped to {account_id}",
            )
            return str(account_id)
        # Jira returned user(s) but no accountId — log and treat as mapping failure
        logger.warning("Jira user has no accountId", email=email)
        audit_log(
            logger, "ticket_create", actor_id=user_id, status="reporter_mapping_failed", message="Jira user has no accountId"
        )
        return None
    except Exception:
        logger.warning("Jira user search failed", email=email, exc_info=True)
        audit_log(
            logger, "ticket_create", actor_id=user_id, status="reporter_mapping_failed", message="Jira user search failed"
        )
        return None

    return None  # Defensive: should not reach here given logic above
