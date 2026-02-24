"""SQS retry queue for failed Jira→Slack status notifications (Story 5.7).

When run_status_notify fails (Slack API error, timeout), the webhook handler
enqueues the event to SQS for async retry. Consumer processes with exponential
backoff; messages exceeding max receive count go to DLQ.

SQS queue setup (IaC for prod):
- Create main queue (e.g. status-notify-queue) and DLQ (e.g. status-notify-dlq)
- Main queue redrive policy: deadLetterTargetArn=<DLQ_ARN>, maxReceiveCount=5
- DLQ: optional; configure alerts for messages landing in DLQ
- Terraform/CloudFormation: aws_sqs_queue resource with redrive_policy

Retry configuration (config/settings.py):
- STATUS_NOTIFY_MAX_RECEIVE_COUNT: max attempts before dead-letter (default 5)
- STATUS_NOTIFY_VISIBILITY_TIMEOUT: base visibility timeout in seconds (default 60)
- Exponential backoff: visibility scales as base * 2^(receiveCount-1), capped at 12h
"""

import json

from config.logging import audit_log, get_logger
from config.settings import (
    AWS_REGION,
    STATUS_NOTIFY_QUEUE_URL,
    STATUS_NOTIFY_VISIBILITY_TIMEOUT,
)

logger = get_logger(__name__)

# Cached SQS client (lazy init, reused across calls)
_sqs_client = None


def _reset_sqs_client() -> None:
    """Reset cached SQS client. Used by tests to ensure fresh mocks."""
    global _sqs_client
    _sqs_client = None


def _get_sqs_client():
    """Get or create cached SQS client."""
    global _sqs_client
    if _sqs_client is None:
        import boto3

        _sqs_client = boto3.client("sqs", region_name=AWS_REGION)
    return _sqs_client


def _is_valid_status_event(event: dict) -> bool:
    """Validate event has required keys for run_status_notify."""
    return (
        isinstance(event, dict)
        and bool(event.get("initiative_key"))
        and event.get("new_status") is not None
    )


def enqueue_status_event(event: dict) -> bool:
    """Enqueue status event to SQS for retry. Returns True on success, False on failure.

    Args:
        event: {initiative_key, new_status, project_key} from webhook

    Returns:
        True if enqueued successfully, False if queue disabled or enqueue failed
    """
    if not STATUS_NOTIFY_QUEUE_URL or not STATUS_NOTIFY_QUEUE_URL.strip():
        logger.info(
            "would enqueue (STATUS_NOTIFY_QUEUE_URL not set, local dev)",
            resource_id=event.get("initiative_key"),
        )
        return False

    try:
        client = _get_sqs_client()
        body = json.dumps(event)
        client.send_message(QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(), MessageBody=body)
        audit_log(
            logger,
            "status_notify_enqueue",
            resource_id=event.get("initiative_key"),
            status="success",
            message="Event enqueued for retry",
            new_status=event.get("new_status"),
        )
        return True
    except Exception:
        audit_log(
            logger,
            "status_notify_enqueue",
            resource_id=event.get("initiative_key"),
            status="failed",
            message="SQS send_message failed",
            new_status=event.get("new_status"),
        )
        logger.exception("failed to enqueue status event")
        return False


def process_one_message() -> bool:
    """Process one message from the queue. Returns True if a message was processed.

    Consumer entrypoint: receives message, calls run_status_notify, deletes on success.
    On failure: do not delete; message returns to queue after visibility timeout.
    Exponential backoff: visibility timeout scales with ApproximateReceiveCount.
    """
    if not STATUS_NOTIFY_QUEUE_URL or not STATUS_NOTIFY_QUEUE_URL.strip():
        logger.debug("process_one_message skipped: STATUS_NOTIFY_QUEUE_URL not set")
        return False

    try:
        client = _get_sqs_client()
        resp = client.receive_message(
            QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(),
            MaxNumberOfMessages=1,
            WaitTimeSeconds=1,
            VisibilityTimeout=STATUS_NOTIFY_VISIBILITY_TIMEOUT,
            AttributeNames=["ApproximateReceiveCount"],
        )
        messages = resp.get("Messages") or []
        if not messages:
            return False

        msg = messages[0]
        receipt_handle = msg.get("ReceiptHandle")
        body = msg.get("Body", "{}")

        # Exponential backoff: extend visibility for retries (AC #2)
        attrs = msg.get("Attributes") or {}
        receive_count = int(attrs.get("ApproximateReceiveCount", "1"))
        if receive_count > 1:
            backoff_timeout = min(
                STATUS_NOTIFY_VISIBILITY_TIMEOUT * (2 ** (receive_count - 1)),
                43200,  # Cap at 12 hours
            )
            client.change_message_visibility(
                QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(),
                ReceiptHandle=receipt_handle,
                VisibilityTimeout=int(backoff_timeout),
            )
            logger.debug(
                "exponential backoff: receive_count=%s, visibility=%ss",
                receive_count,
                backoff_timeout,
            )

        try:
            event = json.loads(body)
        except json.JSONDecodeError:
            logger.warning("invalid JSON in SQS message, deleting to avoid poison pill", body=body[:200])
            client.delete_message(
                QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(),
                ReceiptHandle=receipt_handle,
            )
            return True

        if not _is_valid_status_event(event):
            logger.warning(
                "invalid event schema (missing initiative_key/new_status/project_key), deleting",
                body=body[:200],
            )
            client.delete_message(
                QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(),
                ReceiptHandle=receipt_handle,
            )
            return True

        from flows.status_notify import run_status_notify

        try:
            run_status_notify(event)
            client.delete_message(
                QueueUrl=STATUS_NOTIFY_QUEUE_URL.strip(),
                ReceiptHandle=receipt_handle,
            )
            return True
        except Exception:
            logger.exception(
                "run_status_notify failed; message will reappear after visibility timeout",
                resource_id=event.get("initiative_key"),
            )
            # Do not delete - message returns to queue after visibility timeout
            return True  # We "processed" it (attempted)
    except Exception:
        logger.exception("process_one_message failed")
        return False
