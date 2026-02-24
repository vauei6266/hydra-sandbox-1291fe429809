"""Ticket creation flow: extract → create Jira ticket (Story 3.3).

Orchestrates: NL extraction, related initiatives/KB search, Jira create, duplication label.
Story 3.4: Posts Block Kit confirmation instead of plain text.
"""

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.blocks.ticket_confirmation import build_ticket_confirmation_blocks
from flows.guided_prompts import post_guided_prompt
from tools.confluence.search_kb import search_confluence_kb
from tools.extraction.extractor import ExtractionResult, extract_initiative
from tools.jira.client import JiraClient
from tools.user_mapping import resolve_slack_user_to_jira_account_id

logger = get_logger(__name__)


def run_ticket_creation(
    description: str,
    user_id: str,
    channel_id: str,
    thread_ts: str | None,
    client: WebClient | None = None,
    *,
    dedup_results: list[dict] | None = None,
    extraction_result: ExtractionResult | None = None,
) -> None:
    """Extract structured data, create Jira Initiative, post result to thread.

    - Extract via Bedrock (or use extraction_result when provided, e.g. from guided prompt)
    - Search related initiatives and KB
    - Create ticket with labels (tech_stack + potential-duplicate if partial matches)
    - Post success or error message

    Story 5.3: extraction_result bypasses extract+guided-prompt when continuing from clarification.
    """
    if not client or not channel_id:
        audit_log(logger, "ticket_create", actor_id=user_id, status="skipped", message="No client or channel")
        return

    # When continuing from guided prompt, skip extract
    if extraction_result is not None:
        # Post progress indicator so user gets immediate feedback (Architecture: never leave without response)
        try:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text="Creating ticket…",
            )
        except Exception:
            logger.exception("Failed to post progress indicator")
        result = extraction_result
    else:
        # Progress indicator (UX: "Creating ticket…" for async operations)
        try:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text="Creating ticket…",
            )
        except Exception:
            logger.exception("Failed to post progress indicator")
            try:
                client.chat_postMessage(channel=channel_id, thread_ts=thread_ts, text="Working on it…")
            except Exception:
                pass

        # Extract (Story 5.3: returns ExtractionResult | None)
        result = extract_initiative(description, actor_id=user_id)

    if not result:
        try:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text="Could not extract info. Please try rephrasing.",
            )
        except Exception:
            logger.exception("Failed to post extraction failure")
        return

    extracted = result.extracted
    missing_fields = result.missing_fields

    # Story 5.3: Guided prompts — if missing guideable fields and we have thread context, post prompt
    if missing_fields and thread_ts:
        if post_guided_prompt(
            client=client,
            channel_id=channel_id,
            thread_ts=thread_ts,
            user_id=user_id,
            description=description,
            extracted=extracted,
            missing_fields=missing_fields,
            dedup_results=dedup_results,
        ):
            return  # User will reply or skip; handler will continue flow

    # Build description: problem_statement + description + related KB
    full_desc = extracted.problem_statement or ""
    if extracted.description:
        full_desc = f"{full_desc}\n\n{extracted.description}".strip() if full_desc else extracted.description

    # Related initiatives: search for context, append to description, link via Jira API after create
    jira = JiraClient()
    related_initiatives = jira.search_initiatives(extracted.summary, actor_id=user_id)
    if related_initiatives:
        lines = []
        for r in related_initiatives[:5]:
            key = r.get("key", "")
            summary = r.get("summary", "")
            url = r.get("url", "")
            lines.append(f"- {key}: {summary}" + (f" ({url})" if url else ""))
        related_section = "\n\nRelated initiatives:\n" + "\n".join(lines)
        full_desc = f"{full_desc}{related_section}"

    # KB search
    kb_pages = search_confluence_kb(extracted.summary, actor_id=user_id)
    if kb_pages:
        kb_section = "\n\nRelated KB:\n" + "\n".join(f"- [{p['title']}]({p['url']})" for p in kb_pages[:5])
        full_desc = f"{full_desc}{kb_section}"

    # Labels: tech_stack + potential-duplicate when dedup had partial matches
    labels = list(extracted.tech_stack) if extracted.tech_stack else []
    if dedup_results and len(dedup_results) > 0:
        labels.append("potential-duplicate")

    # Custom fields - map extracted enums to Jira via createmeta
    custom_fields: dict = {}
    try:
        projects = jira.get_create_metadata(
            project_keys=jira.project_key,
            issuetype_names="Initiative",
            actor_id=user_id,
        )
        custom_fields = jira._build_custom_fields(
            projects,
            cross_team_impact=extracted.cross_team_impact or "",
            tool_project_type=extracted.tool_project_type or "",
            owning_team=extracted.owning_team or "",
        )
    except Exception:
        logger.warning("Could not resolve custom fields from createmeta", exc_info=True)

    # Resolve reporter from Slack user (Story 5.1); if mapping fails, create without reporter
    reporter_account_id: str | None = None
    try:
        reporter_account_id = resolve_slack_user_to_jira_account_id(client, user_id, jira_client=jira)
    except Exception:
        logger.warning("Reporter mapping failed", user_id=user_id, exc_info=True)

    try:
        result = jira.create_issue(
            summary=extracted.summary,
            description=full_desc or "(No description)",
            issuetype="Initiative",
            labels=labels if labels else None,
            custom_fields=custom_fields if custom_fields else None,
            actor_id=user_id,
            reporter_account_id=reporter_account_id,
        )
    except Exception:
        logger.exception("Jira create failed")
        audit_log(logger, "ticket_create", actor_id=user_id, status="failed", message="Jira create raised")
        try:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text="Ticket creation failed. Please try again.",
            )
        except Exception:
            logger.exception("Failed to post create error")
        return

    ticket_url = result.get("url", "")
    ticket_key = result.get("key", "")
    # Status not in create response; use "Created" per Dev Notes
    status = "Created"

    # Link related initiatives via Jira issueLink API (AC3)
    for r in related_initiatives[:5]:
        related_key = r.get("key", "")
        if related_key and related_key != ticket_key:
            jira.link_issues(ticket_key, related_key, link_type="Relates", actor_id=user_id)

    has_duplication_note = bool(dedup_results)
    blocks, fallback_text = build_ticket_confirmation_blocks(
        ticket_key=ticket_key,
        ticket_url=ticket_url,
        summary=extracted.summary or "",
        status=status,
        related_initiatives=related_initiatives,
        has_duplication_note=has_duplication_note,
    )
    try:
        client.chat_postMessage(
            channel=channel_id,
            thread_ts=thread_ts,
            blocks=blocks,
            text=fallback_text,
        )
    except Exception:
        logger.exception("Failed to post success message")
        try:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text=fallback_text,
            )
        except Exception:
            logger.exception("Failed to post fallback success text")
