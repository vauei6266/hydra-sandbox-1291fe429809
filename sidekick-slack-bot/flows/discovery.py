import threading

from slack_sdk import WebClient

from config.logging import audit_log, get_logger
from flows.blocks.discovery_result import build_discovery_blocks
from tools.confluence.search_kb import search_confluence_kb
from tools.jira.search_initiatives import search_jira_initiatives
from tools.semantic_rank import rank_discovery_results

logger = get_logger(__name__)


def run_discovery(
    query: str,
    user_id: str,
    channel_id: str,
    thread_ts: str | None,
    say=None,
    client: WebClient | None = None,
) -> None:
    """Orchestrate a discovery query. Calls Jira and Confluence search, combines results,
    posts Block Kit blocks with existing/partial/none labels.
    """
    audit_log(logger, "search", actor_id=user_id, status="started", message="Discovery query received", query=query)

    try:
        initiatives = search_jira_initiatives(query=query, actor_id=user_id)
        kb_pages = []
        try:
            kb_pages = search_confluence_kb(query=query, actor_id=user_id)
        except Exception:
            logger.exception("Confluence KB search failed; posting Jira results only")
        initiatives, kb_pages = rank_discovery_results(query, initiatives, kb_pages, actor_id=user_id)
        blocks, fallback_text = build_discovery_blocks(initiatives, kb_pages)

        if client and channel_id:
            client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                blocks=blocks,
                text=fallback_text,
            )
        elif say:
            say(blocks=blocks, text=fallback_text, thread_ts=thread_ts)

        audit_log(
            logger,
            "slack_send",
            actor_id=user_id,
            status="completed",
            message="Discovery results posted",
            resource_id=channel_id,
            query=query,
        )
        audit_log(logger, "search", actor_id=user_id, status="completed", message="Discovery responded", query=query)
    except Exception:
        logger.exception("Discovery flow failed")
        audit_log(logger, "error", actor_id=user_id, status="failed", message="Discovery flow error", query=query)
        fallback = "Search failed — please try again"
        try:
            if client and channel_id:
                client.chat_postMessage(channel=channel_id, thread_ts=thread_ts, text=fallback)
            elif say:
                say(text=fallback, thread_ts=thread_ts)
        except Exception:
            logger.exception("Failed to post error fallback")


def run_discovery_async(
    query: str,
    user_id: str,
    channel_id: str,
    thread_ts: str | None,
    say=None,
    client: WebClient | None = None,
) -> threading.Thread:
    """Run discovery in a background thread. Returns the thread for test joins."""
    t = threading.Thread(
        target=run_discovery,
        kwargs=dict(query=query, user_id=user_id, channel_id=channel_id, thread_ts=thread_ts, say=say, client=client),
        daemon=True,
    )
    t.start()
    return t
