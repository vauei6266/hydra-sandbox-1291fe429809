"""Status notification flow (Story 4.1, 4.2, 4.3, 4.4).

Receives event (initiative_key, new_status), enriches with reporter and Slack user ID,
hands off to Slack notification. Story 4.1: stub that logs event.
Story 4.2: approval Block Kit and DM/thread post when new_status == "Approved".

Retry: MVP logs failure and retries 2-3x with exponential backoff. SQS recommended for prod.
"""

import time

from slack_sdk import WebClient

from config.green_stack import GREEN_STACK, KB_REFERENCES
from config.logging import audit_log, get_logger
from config.settings import APPROVAL_FALLBACK_CHANNEL, JIRA_BASE_URL, SLACK_BOT_TOKEN
from flows.blocks.approval_notification import build_approval_notification_blocks
from flows.blocks.generic_status_notification import build_generic_status_notification_blocks
from flows.blocks.rejection_notification import build_rejection_notification_blocks
from tools.jira.client import JiraClient

logger = get_logger(__name__)

# Retry config (Task 4, AC #4)
MAX_RETRIES = 3
INITIAL_BACKOFF_SEC = 1.0


def _lookup_slack_user_by_email(client: WebClient, email: str | None) -> str | None:
    """Look up Slack user ID by email. Returns None if not found or email missing."""
    if not email or not email.strip():
        return None
    try:
        resp = client.users_lookupByEmail(email=email.strip())
        if resp.get("ok") and isinstance(resp.get("user"), dict):
            return resp["user"].get("id")
    except Exception:
        logger.warning("users_lookupByEmail failed", email=email, exc_info=True)
    return None


def _adf_to_plain_text(node: dict | str, max_chars: int = 500) -> str:
    """Extract plain text from Jira ADF (Atlassian Document Format) node. Fallback: str() for non-ADF."""
    if isinstance(node, str):
        return node[:max_chars]
    if not isinstance(node, dict):
        return str(node)[:max_chars]
    text_parts: list[str] = []
    content = node.get("content") or []
    for child in content:
        if not isinstance(child, dict):
            continue
        if child.get("type") == "text":
            text_parts.append((child.get("text") or ""))
        elif child.get("type") in ("paragraph", "bulletList", "orderedList"):
            text_parts.append(_adf_to_plain_text(child, max_chars))
    result = " ".join(text_parts).strip()[:max_chars]
    return result if result else str(node)[:max_chars]


def _extract_urls_from_adf(node: dict | None, found: list[str] | None = None) -> list[str]:
    """Extract http(s) URLs from Jira ADF (links, inlineCard). Deduplicated."""
    if found is None:
        found = []
    if not node or not isinstance(node, dict):
        return found
    content = node.get("content") or []
    for child in content:
        if not isinstance(child, dict):
            continue
        if child.get("type") == "text":
            for mark in child.get("marks") or []:
                if isinstance(mark, dict) and mark.get("type") == "link":
                    href = (mark.get("attrs") or {}).get("href", "")
                    if href and href.startswith(("http://", "https://")) and href not in found:
                        found.append(href)
        elif child.get("type") == "inlineCard":
            url = (child.get("attrs") or {}).get("url", "")
            if url and url.startswith(("http://", "https://")) and url not in found:
                found.append(url)
        elif child.get("type") in ("paragraph", "bulletList", "orderedList", "doc"):
            _extract_urls_from_adf(child, found)
    return found


def _extract_blueprint_and_kb_from_issue(issue_data: dict | None) -> tuple[list[str], list[str]]:
    """Extract blueprint and KB URLs from Jira issue (description, custom fields). AC #2.

    Returns (blueprint_links, kb_references). Confluence/wiki/atlassian URLs -> KB.
    Other http URLs in custom fields -> blueprint candidates.
    """
    blueprint_links: list[str] = []
    kb_refs: list[str] = []
    urls: list[str] = []

    if not issue_data:
        return blueprint_links, list(KB_REFERENCES) if KB_REFERENCES else []

    fields = issue_data.get("fields") or {}
    desc = fields.get("description")
    if isinstance(desc, dict):
        urls.extend(_extract_urls_from_adf(desc))

    for _key, val in fields.items():
        if _key.startswith("customfield_"):
            if isinstance(val, str) and val.startswith(("http://", "https://")):
                urls.append(val)
            elif isinstance(val, dict):
                u = val.get("url") or val.get("value") or val.get("self", "")
                if isinstance(u, str) and u.startswith(("http://", "https://")):
                    urls.append(u)

    kb_patterns = ("confluence", "wiki", "/pages/", "/kb/", "atlassian")
    for u in urls:
        if u in blueprint_links or u in kb_refs:
            continue
        ul = u.lower()
        if any(p in ul for p in kb_patterns):
            kb_refs.append(u)
        else:
            blueprint_links.append(u)

    if not kb_refs and KB_REFERENCES:
        kb_refs = list(KB_REFERENCES)
    return blueprint_links[:5], kb_refs[:5]


def _extract_related_initiatives(issue_data: dict | None, base_url: str) -> list[dict]:
    """Extract related initiatives from issuelinks. Returns list of {key, url, potential_overlap}.

    Note: potential_overlap is derived from the parent issue's labels (potential-duplicate,
    potential-overlap). Per-link overlap would require fetching each linked issue's labels.
    """
    if not issue_data:
        return []
    issuelinks = issue_data.get("issuelinks") or []
    labels = set(str(lb).lower() for lb in issue_data.get("labels") or [])
    overlap_labels = {"potential-duplicate", "potential-overlap", "potential_overlap"}
    has_overlap_label = bool(labels & overlap_labels)

    base = (base_url or "").strip().rstrip("/")
    results = []
    seen = set()
    for link in issuelinks:
        if not isinstance(link, dict):
            continue
        other = link.get("inwardIssue") or link.get("outwardIssue")
        if not isinstance(other, dict):
            continue
        key = other.get("key", "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        url = f"{base}/browse/{key}" if base else ""
        results.append(
            {
                "key": key,
                "url": url,
                "potential_overlap": has_overlap_label,
            }
        )
    return results


def _extract_approval_metadata(issue_data: dict | None) -> dict:
    """Extract approval/rejection metadata from issue (resolution, comment, custom fields)."""
    if not issue_data:
        return {}
    metadata = {}
    if issue_data.get("resolution"):
        metadata["resolution"] = issue_data["resolution"]
    fields = issue_data.get("fields") or {}
    comment = fields.get("comment")
    if isinstance(comment, dict) and comment.get("comments"):
        comments = comment["comments"]
        if comments:
            last = comments[-1]
            if isinstance(last, dict) and last.get("body"):
                metadata["last_comment"] = _adf_to_plain_text(last["body"], 500)
    return metadata


def run_status_notify(
    event: dict,
    *,
    jira_client: JiraClient | None = None,
    slack_client: WebClient | None = None,
) -> None:
    """Process status change event. Enriches with reporter, Slack ID, metadata. 4.1: logs; 4.2–4.4: sends Slack message.

    Args:
        event: {initiative_key, new_status, project_key} from webhook
    """
    initiative_key = event.get("initiative_key") or ""
    new_status = event.get("new_status") or ""

    jira = jira_client or JiraClient()
    slack = slack_client or (WebClient(token=SLACK_BOT_TOKEN) if SLACK_BOT_TOKEN else None)

    reporter_slack_id: str | None = None
    reporter_email: str | None = None
    approval_metadata: dict = {}

    include_links = new_status in ("Approved", "Declined")
    issue_data = jira.get_issue(initiative_key, include_issuelinks=include_links)
    if issue_data:
        reporter = issue_data.get("reporter")
        if isinstance(reporter, dict):
            reporter_email = reporter.get("emailAddress")
        approval_metadata = _extract_approval_metadata(issue_data)
        if slack and reporter_email:
            reporter_slack_id = _lookup_slack_user_by_email(slack, reporter_email)

    enriched = {
        "initiative_key": initiative_key,
        "new_status": new_status,
        "reporter_slack_id": reporter_slack_id,
        "reporter_email": reporter_email,
        "approval_metadata": approval_metadata,
        "issue_data": issue_data,
    }

    # Execute with retry (Story 4.1: handoff; 4.2: approval Block Kit + Slack post)
    last_error: BaseException | None = None
    for attempt in range(MAX_RETRIES):
        try:
            _do_handoff(enriched, jira_client=jira, slack_client=slack)
            audit_log(
                logger,
                "slack_send",
                resource_id=initiative_key,
                status="handoff",
                message="status_notify received event",
                new_status=new_status,
            )
            logger.info("status_notify event", **{k: v for k, v in enriched.items() if v is not None})
            return
        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES - 1:
                delay = INITIAL_BACKOFF_SEC * (2**attempt)
                logger.warning(
                    "status_notify attempt %s failed, retrying in %s s",
                    attempt + 1,
                    delay,
                    exc_info=True,
                    resource_id=initiative_key,
                )
                time.sleep(delay)
            else:
                audit_log(
                    logger,
                    "slack_send",
                    resource_id=initiative_key,
                    status="failed",
                    message="status_notify failed after retries",
                    new_status=new_status,
                )
                logger.exception("status_notify failed after %s retries", MAX_RETRIES)
                raise last_error from last_error


def _do_handoff(
    enriched: dict,
    *,
    jira_client: JiraClient | None = None,
    slack_client: WebClient | None = None,
) -> None:
    """Perform handoff (4.1: log; 4.2: approval Block Kit + DM when Approved; 4.3: rejection when Declined)."""
    new_status = enriched.get("new_status") or ""
    initiative_key = enriched.get("initiative_key") or ""

    if new_status == "Declined" and slack_client:
        reporter_slack_id = enriched.get("reporter_slack_id")
        issue_data = enriched.get("issue_data")
        approval_metadata = enriched.get("approval_metadata") or {}
        jira_base = (JIRA_BASE_URL or "").strip().rstrip("/")
        initiative_url = f"{jira_base}/browse/{initiative_key}" if jira_base and initiative_key else ""

        resolution = approval_metadata.get("resolution", "Declined")
        last_comment = approval_metadata.get("last_comment", "")
        rejection_reason = f"{resolution}: {last_comment}".strip(": ").strip() or "Your initiative was declined."

        related = _extract_related_initiatives(issue_data, jira_base) if issue_data else []
        _, kb_references = _extract_blueprint_and_kb_from_issue(issue_data)
        suggested_docs = kb_references or []

        blocks, fallback = build_rejection_notification_blocks(
            initiative_key=initiative_key,
            initiative_url=initiative_url,
            rejection_reason=rejection_reason,
            related_initiatives=related,
            suggested_docs=suggested_docs,
        )

        channel_id = reporter_slack_id or (APPROVAL_FALLBACK_CHANNEL.strip() or None)
        if channel_id:
            kwargs = {"channel": channel_id, "blocks": blocks, "text": fallback}
            thread_ts = enriched.get("thread_ts")
            channel_for_thread = enriched.get("channel_id")
            if thread_ts and channel_for_thread:
                kwargs["channel"] = channel_for_thread
                kwargs["thread_ts"] = thread_ts
            slack_client.chat_postMessage(**kwargs)
            audit_log(
                logger,
                "slack_send",
                resource_id=initiative_key,
                status="sent",
                message="rejection notification sent",
                new_status=new_status,
            )
        else:
            logger.warning(
                "Declined initiative has no reporter_slack_id and no APPROVAL_FALLBACK_CHANNEL; cannot send",
                resource_id=initiative_key,
                reporter_email=enriched.get("reporter_email"),
            )

    elif new_status == "Approved" and slack_client:
        reporter_slack_id = enriched.get("reporter_slack_id")
        issue_data = enriched.get("issue_data")
        jira_base = (JIRA_BASE_URL or "").strip().rstrip("/")
        initiative_url = f"{jira_base}/browse/{initiative_key}" if jira_base and initiative_key else ""

        summary = (issue_data.get("summary") or "") if issue_data else ""
        related = _extract_related_initiatives(issue_data, jira_base) if issue_data else []
        blueprint_links, kb_references = _extract_blueprint_and_kb_from_issue(issue_data)

        blocks, fallback = build_approval_notification_blocks(
            initiative_key=initiative_key,
            initiative_url=initiative_url,
            summary=summary,
            standards_links=GREEN_STACK,
            blueprint_links=blueprint_links,
            kb_references=kb_references,
            related_initiatives=related,
        )

        channel_id = reporter_slack_id or (APPROVAL_FALLBACK_CHANNEL.strip() or None)
        if channel_id:
            kwargs = {"channel": channel_id, "blocks": blocks, "text": fallback}
            thread_ts = enriched.get("thread_ts")
            channel_for_thread = enriched.get("channel_id")
            if thread_ts and channel_for_thread:
                kwargs["channel"] = channel_for_thread
                kwargs["thread_ts"] = thread_ts
            slack_client.chat_postMessage(**kwargs)
            audit_log(
                logger,
                "slack_send",
                resource_id=initiative_key,
                status="sent",
                message="approval notification sent",
                new_status=new_status,
            )
        else:
            logger.warning(
                "Approved initiative has no reporter_slack_id and no APPROVAL_FALLBACK_CHANNEL; cannot send",
                resource_id=initiative_key,
                reporter_email=enriched.get("reporter_email"),
            )

    else:
        # Generic status (In Progress, Backlog, Done, To Do, In Review, etc.) - Story 4.4
        if slack_client:
            issue_data = enriched.get("issue_data")
            summary = (issue_data.get("summary") or "") if issue_data else ""
            jira_base = (JIRA_BASE_URL or "").strip().rstrip("/")
            initiative_url = f"{jira_base}/browse/{initiative_key}" if jira_base and initiative_key else ""

            blocks, fallback = build_generic_status_notification_blocks(
                initiative_key=initiative_key,
                initiative_url=initiative_url,
                new_status=new_status,
                summary=summary or None,
            )

            reporter_slack_id = enriched.get("reporter_slack_id")
            channel_id = reporter_slack_id or (APPROVAL_FALLBACK_CHANNEL.strip() or None)
            if channel_id:
                kwargs = {"channel": channel_id, "blocks": blocks, "text": fallback}
                thread_ts = enriched.get("thread_ts")
                channel_for_thread = enriched.get("channel_id")
                if thread_ts and channel_for_thread:
                    kwargs["channel"] = channel_for_thread
                    kwargs["thread_ts"] = thread_ts
                slack_client.chat_postMessage(**kwargs)
                audit_log(
                    logger,
                    "slack_send",
                    resource_id=initiative_key,
                    status="sent",
                    message="generic status notification sent",
                    new_status=new_status,
                )
            else:
                logger.warning(
                    "Generic status initiative has no reporter_slack_id and no APPROVAL_FALLBACK_CHANNEL; cannot send",
                    resource_id=initiative_key,
                    reporter_email=enriched.get("reporter_email"),
                )

    logger.info("status_notify handoff", **{k: v for k, v in enriched.items() if k != "issue_data" and v is not None})
