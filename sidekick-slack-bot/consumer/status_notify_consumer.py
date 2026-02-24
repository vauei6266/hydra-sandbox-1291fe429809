"""SQS consumer for status notify retry queue (Story 5.7).

Lambda or ECS entrypoint: receives from SQS, calls run_status_notify, deletes on success.
Usage:
  - Lambda: Configure SQS as event source; handler receives event, processes each record
  - ECS/cron: Run `python -m consumer.status_notify_consumer` in a loop
"""

import json

from config.logging import get_logger
from flows.status_notify import run_status_notify
from tools.jira.status_notify_queue import _is_valid_status_event, process_one_message

logger = get_logger(__name__)


def lambda_handler(event: dict, context: object) -> dict:
    """Lambda handler for SQS event source. Processes each SQS record."""
    records = event.get("Records") or []
    processed = 0
    for record in records:
        body = record.get("body", "{}")
        try:
            ev = json.loads(body)
        except json.JSONDecodeError:
            logger.warning(
                "invalid JSON in SQS record, skipping (message will be deleted)",
                body=body[:200],
            )
            continue

        if not _is_valid_status_event(ev):
            logger.warning(
                "invalid event schema (missing initiative_key/new_status), skipping",
                body=body[:200],
            )
            continue

        try:
            run_status_notify(ev)
            processed += 1
        except Exception:
            raise  # Lambda will retry; do not delete message
        # Success: Lambda auto-deletes on normal return
    return {"statusCode": 200, "processed": processed}


def main() -> None:
    """Polling entrypoint for ECS/cron. Process one message per invocation."""
    process_one_message()


if __name__ == "__main__":
    main()
