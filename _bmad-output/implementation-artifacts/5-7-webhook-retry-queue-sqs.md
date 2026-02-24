# Story 5.7: Webhook Retry Queue (SQS)

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a developer,
I want failed Jira webhook→Slack deliveries to be retried via a queue,
so that status notifications are reliably delivered even when Slack or the bot is temporarily unavailable (Architecture, Story 4.1).

## Acceptance Criteria

1. **Given** the Jira webhook handler receives status change events (Story 4.1)
   **When** run_status_notify fails (e.g., Slack API error, timeout)
   **Then** the event is sent to an SQS queue (or equivalent) for retry

2. **And** a consumer processes the queue with exponential backoff

3. **And** failed messages are retried up to a configured limit before dead-letter

4. **And** the webhook handler returns 200 to Jira promptly to avoid Jira retries

5. **And** retry configuration (max attempts, backoff) is documented

## Tasks / Subtasks

- [x] Task 1: SQS queue and config (AC: #1, #3, #5)
  - [x] Create SQS queue (or document IaC/Terraform/CloudFormation for prod)
  - [x] Add STATUS_NOTIFY_QUEUE_URL, STATUS_NOTIFY_DLQ_URL (optional), AWS_REGION to config/settings.py
  - [x] Add SQS retry config: max receive count (e.g., 5), visibility timeout for backoff
  - [x] Document retry configuration in docstring or docs

- [x] Task 2: Enqueue on failure (AC: #1, #4)
  - [x] In webhook_handler: on run_status_notify failure, enqueue event JSON to SQS
  - [x] Webhook handler returns 200 immediately after enqueue (or after parse failure)
  - [x] Never block Jira webhook response on Slack delivery

- [x] Task 3: SQS consumer / processor (AC: #2, #3)
  - [x] Create consumer that receives from queue, calls run_status_notify, deletes on success
  - [x] On failure: do not delete; message returns to queue after visibility timeout (exponential backoff via SQS redrive or manual)
  - [x] Configure DLQ redrive policy for messages exceeding max attempts

- [x] Task 4: Local dev and tests (AC: all)
  - [x] Support local dev without SQS (env var to disable enqueue; log and return 200)
  - [x] Unit tests: webhook enqueues on failure; consumer processes and deletes
  - [x] Mock boto3 SQS client in tests
  - [x] Ruff check and format; pytest

## Dev Notes

### Developer Context

**Epic 5 objective:** Implement remaining architecture and product decisions. Story 5.7 adds **SQS retry queue** for failed Jira→Slack status notifications. Architecture: "Jira → Slack events: Queue (e.g. SQS) for retries recommended." Story 4.1 AC: "failed deliveries are retried (queue recommended per architecture)."

**Story placement:** Seventh (final) story in Epic 5. Depends on Story 4.1 (webhook handler, status_notify flow). Current implementation: webhook calls `run_status_notify` directly; on failure after 3 in-process retries, logs exception and returns 200. No SQS—failures are lost.

**FRs covered:** Architecture gap (webhook retry queue). NFR5 (ack 3s) preserved—webhook returns 200 promptly.

**Critical constraint:** Webhook MUST return 200 to Jira within seconds. Jira retries webhooks on non-2xx; we must not trigger Jira retries. Failed Slack delivery → enqueue for async retry.

### Implementation Approach (CRITICAL)

**Current state:**
- `tools/jira/webhook_handler.py`: `handle_jira_webhook_request` → `parse_jira_webhook` → `asyncio.to_thread(run_status_notify, event)`. On exception: log, return 200.
- `flows/status_notify.py`: `run_status_notify` enriches event, calls `_do_handoff` (Slack post). In-process retries: MAX_RETRIES=3, INITIAL_BACKOFF_SEC=1.0. Comment: "SQS recommended for prod."
- No SQS, no queue consumer.

**Target state:**
- Webhook: try `run_status_notify`; on failure → enqueue event to SQS, return 200. Option: skip in-process retries in webhook path and always enqueue for first attempt (simpler) OR keep 1–2 quick retries then enqueue.
- New module: `tools/jira/status_notify_queue.py` or `tools/sqs/` — `enqueue_status_event(event)`, `process_queue()` or consumer entrypoint.
- Consumer: Lambda (event source: SQS) or ECS task / cron polling. Receives message, deserializes event, calls `run_status_notify`, deletes on success.
- SQS: main queue + DLQ. Redrive policy: maxReceiveCount=5 (configurable). Visibility timeout: 60s+ for backoff.

**Recommended flow:**
1. Webhook: parse → (optional: 1 quick retry) → on failure: `enqueue_status_event(event)` → return 200.
2. Consumer: receive → `run_status_notify(event)` → delete on success; on failure, don't delete (message returns after visibility timeout).
3. SQS visibility timeout: 60s, 120s, 240s... (use ApproximateReceiveCount in message attributes to implement exponential backoff, or rely on SQS default redrive).

### Project Structure Notes

**Target changes:**

```
sidekick-slack-bot/
├── config/
│   └── settings.py                  # MODIFY: add STATUS_NOTIFY_QUEUE_URL, SQS retry config
├── tools/
│   └── jira/
│       ├── webhook_handler.py       # MODIFY: enqueue on run_status_notify failure
│       └── status_notify_queue.py   # NEW: enqueue_status_event, optional process_one for consumer
├── flows/
│   └── status_notify.py             # KEEP: run_status_notify unchanged (consumer calls it)
├── consumer/                        # NEW (optional): Lambda handler or polling script
│   └── status_notify_consumer.py    # Receives from SQS, calls run_status_notify
├── requirements.txt                 # MODIFY: boto3 (likely already present)
├── .env.example                     # MODIFY: STATUS_NOTIFY_QUEUE_URL
└── tests/
    └── tools/jira/
        ├── test_webhook_handler.py  # MODIFY: assert enqueue on failure
        └── test_status_notify_queue.py  # NEW: mock SQS, assert enqueue/process
```

**Alignment with architecture.md:** "tools/jira/webhook_handler.py (Jira → SQS → Lambda or ECS task)". [Source: architecture.md#Requirements to Structure Mapping]

### Technical Requirements

| Item | Requirement |
|------|-------------|
| **SQS Queue** | Create via AWS Console, IaC, or boto3 create_queue. Main queue + DLQ. |
| **Enqueue** | boto3 sqs.send_message(QueueUrl=..., MessageBody=json.dumps(event)). Event: {initiative_key, new_status, project_key}. |
| **Consumer** | Lambda with SQS event source, or ECS/cron script. Invoke run_status_notify(event). Delete message on success. |
| **Visibility Timeout** | 60s default; SQS redrive handles retries. Or use ChangeMessageVisibility for custom backoff. |
| **DLQ** | Redrive policy: maxReceiveCount=5 (configurable). Dead-letter after 5 failed attempts. |
| **Local Dev** | STATUS_NOTIFY_QUEUE_URL empty → log "would enqueue" and return 200; no boto3 call. |
| **Audit** | audit_log for enqueue (action: status_notify_enqueue, status: success/failed). |

### Architecture Compliance

- **API & Communication Patterns:** "Jira → Slack events: Webhooks vs polling TBD. Queue (e.g. SQS) for retries recommended." [Source: architecture.md#API & Communication Patterns]
- **Requirements to Structure Mapping:** "tools/jira/webhook_handler.py (Jira → SQS → Lambda or ECS task)". [Source: architecture.md#Requirements to Structure Mapping]
- **Resilience:** "Define retry, queue, partial response, human handoff." [Source: architecture.md#Cross-Cutting Concerns]

### Library/Framework Requirements

- **boto3:** `pip install boto3` — SQS client: `boto3.client("sqs")`. send_message, receive_message, delete_message.
- **AWS SDK retries:** Boto3 has built-in retries for transient errors. For consumer, handle Slack/Jira API failures explicitly.
- **No new frameworks:** Use standard boto3 SQS; no Celery, no Redis.

### File Structure Requirements

- **Create:** tools/jira/status_notify_queue.py, tests/tools/jira/test_status_notify_queue.py
- **Modify:** tools/jira/webhook_handler.py, config/settings.py, .env.example, tests/tools/jira/test_webhook_handler.py
- **Optional:** consumer/status_notify_consumer.py for Lambda or ECS entrypoint
- **Do NOT modify:** flows/status_notify.py run_status_notify logic (consumer calls it as-is)

### Testing Requirements

- Run `pytest .` before marking done. All existing tests must pass.
- **Mock boto3 SQS:** patch `boto3.client("sqs")`; assert send_message called with correct event JSON when run_status_notify fails.
- **Test webhook:** POST with valid payload, mock run_status_notify to raise → assert enqueue called, response 200.
- **Test consumer:** mock run_status_notify, receive_message returns fixture → assert run_status_notify called, delete_message called on success.
- **Test local dev:** STATUS_NOTIFY_QUEUE_URL="" → assert no boto3 call, log "would enqueue".
- Ruff check and format.

### Previous Story Intelligence

**From Story 5.6 (AgentCore Memory):**
- config/settings.py: Add new env vars (AGENTCORE_MEMORY_ID, AWS_REGION). Same pattern for STATUS_NOTIFY_QUEUE_URL.
- Fallback pattern: when env unset, use safe default (log and skip). Apply for SQS: empty URL → no enqueue, log.
- audit_log: Add action "status_notify_enqueue" for observability.

**From Story 4.1 (Webhook Handler):**
- Webhook returns 200 on parse failure (filtered payload) and on run_status_notify failure. Never return 5xx to Jira.
- asyncio.to_thread for run_status_notify to avoid blocking. Enqueue is fast (single SQS call)—can be sync in handler or offloaded.
- test_webhook_handler: test_post_returns_200_when_status_notify_raises — extend to assert enqueue called.

**From status_notify.py:**
- run_status_notify(event) expects: initiative_key, new_status, project_key. Enqueue this exact dict.
- issue_data is fetched inside run_status_notify (Jira get_issue). Consumer will re-fetch—no need to enqueue enriched data.

### Latest Tech Information

**AWS SQS with Boto3 (2024):**
- `send_message(QueueUrl=url, MessageBody=json.dumps(payload))` — payload up to 256 KB.
- `receive_message(QueueUrl=url, MaxNumberOfMessages=1, WaitTimeSeconds=20, VisibilityTimeout=60)`
- `delete_message(QueueUrl=url, ReceiptHandle=handle)` on success.
- Redrive policy: `{"deadLetterTargetArn": "<DLQ_ARN>", "maxReceiveCount": 5}` on main queue.
- Boto3 has built-in retries for transient AWS errors. For application-level failures (Slack API), do not delete message—it will reappear after visibility timeout.

**Exponential backoff options:**
1. **SQS visibility timeout:** Set VisibilityTimeout on receive; failed messages reappear. Use ApproximateReceiveCount attribute to increase timeout on each receive.
2. **Redrive only:** Let SQS redrive to DLQ after maxReceiveCount. Simpler; backoff is fixed per receive.
3. **Custom:** ChangeMessageVisibility to extend visibility for exponential backoff before returning message to queue.

### Project Context Reference

- No project-context.md found. Primary sources: architecture.md, epics.md, PRD.
- Architecture: "Queue (e.g. SQS) for retries recommended." [Source: architecture.md#API & Communication Patterns]
- Epics: "Webhook retry queue: SQS (or equivalent) for retries when Jira→Slack delivery fails (Architecture, Story 4.1)." [Source: epics.md#Additional Requirements]

### References

- [Source: epics.md#Story 5.7 — Webhook Retry Queue (SQS)]
- [Source: architecture.md#API & Communication Patterns — SQS for retries]
- [Source: architecture.md#Requirements to Structure Mapping — webhook_handler]
- [Source: tools/jira/webhook_handler.py — handle_jira_webhook_request, run_status_notify]
- [Source: flows/status_notify.py — run_status_notify, MAX_RETRIES, _do_handoff]
- [AWS SQS Developer Guide](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/)
- [Boto3 SQS Client](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/sqs.html)

## Dev Agent Record

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

- Implemented SQS retry queue for failed Jira→Slack status notifications. Webhook enqueues on run_status_notify failure; consumer processes with exponential backoff; DLQ for messages exceeding max receive count.
- Added status_notify_enqueue audit action for observability.
- Local dev: STATUS_NOTIFY_QUEUE_URL empty → log "would enqueue" and skip; no boto3 call.
- Code review fixes (2026-02-23): Exponential backoff via ChangeMessageVisibility; Lambda handler tests; log "would enqueue"; Lambda processed count; event schema validation; cached boto3 client; STATUS_NOTIFY_DLQ_URL comment.

### File List

- sidekick-slack-bot/config/settings.py (modified)
- sidekick-slack-bot/config/logging.py (modified)
- sidekick-slack-bot/tools/jira/webhook_handler.py (modified)
- sidekick-slack-bot/tools/jira/status_notify_queue.py (new)
- sidekick-slack-bot/consumer/__init__.py (new)
- sidekick-slack-bot/consumer/status_notify_consumer.py (new)
- sidekick-slack-bot/.env.example (modified)
- sidekick-slack-bot/tests/tools/jira/test_webhook_handler.py (modified)
- sidekick-slack-bot/tests/tools/jira/test_status_notify_queue.py (new)
- sidekick-slack-bot/tests/consumer/test_status_notify_consumer.py (new)

## Change Log

- 2026-02-23: Story 5.7 implementation complete. SQS retry queue, webhook enqueue on failure, consumer with process_one_message, Lambda handler, unit tests, ruff/pytest.
- 2026-02-23: Code review fixes. Exponential backoff (AC #2), Lambda handler tests, log "would enqueue", processed count, event validation, cached boto3 client.
