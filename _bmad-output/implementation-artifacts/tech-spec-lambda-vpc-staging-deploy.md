---
title: 'Deploy Sidekick Slack Bot to Lambda in VPC (Staging)'
slug: 'lambda-vpc-staging-deploy'
created: '2026-02-23'
status: 'done'
stepsCompleted: [1, 2, 3, 4]
tech_stack: ['AWS Lambda', 'API Gateway', 'Terraform', 'VPC', 'Docker', 'Python 3.12', 'slack-bolt', 'Starlette']
files_to_modify: ['sidekick-slack-bot/app.py', 'sidekick-slack-bot/lambda_handler.py', 'sidekick-slack-bot/tests/lambda_handler/test_handler.py', 'infra/terraform/staging/']
code_patterns: ['Bolt SlackRequestHandler', 'Starlette routing', 'Terraform module outputs']
test_patterns: ['pytest', 'mock Lambda event/context']
---

# Tech-Spec: Deploy Sidekick Slack Bot to Lambda in VPC (Staging)

**Created:** 2026-02-23

## Overview

### Problem Statement

The sidekick Slack bot (`sidekick-slack-bot/`) runs locally via Socket Mode. It needs to run on AWS Lambda in the same staging VPC that AgentCore uses, so it can reach Bedrock/AgentCore Memory and other internal resources. The deployment should follow a pattern similar to captain-crash-lambda (Lambda in VPC).

### Solution

Add Terraform resources to staging that deploy the Slack bot as a Lambda function with VPC configuration. Use the existing staging VPC, subnets, and security group from `cld_bedrock_agentcore` module outputs. Expose API Gateway HTTP API for Slack Events API and Jira webhooks. Adapt the Bolt app from Socket Mode to HTTP mode using `slack_bolt.adapter.aws_lambda.SlackRequestHandler`.

### Scope

**In Scope:**
- Lambda function in staging VPC (same vpc_id, subnet_ids, security_group_id as AgentCore)
- API Gateway HTTP API with routes for Slack events, interactions, shortcuts, and Jira webhook
- Terraform in `infra/terraform/staging/`
- Bolt app adaptation for Lambda (SlackRequestHandler)
- Unified Lambda handler for Slack + Jira (path-based routing)
- Secrets via SSM Parameter Store or env vars
- IAM role for Lambda (Bedrock AgentCore, VPC ENI, CloudWatch Logs)

**Out of Scope:**
- SQS retry queue (defer)
- Production deployment (staging first)
- Root AgentCore agent changes

---

## Context for Development

### Codebase Patterns

- **Staging Terraform:** `infra/terraform/staging/main.tf` uses `cld_bedrock_agentcore`; outputs: `vpc_id`, `subnet_ids`, `security_group_id`
- **Slack bot:** `sidekick-slack-bot/` — Bolt app, `webhook_server.py` (Starlette) for Jira
- **Bolt Lambda:** `slack_bolt.adapter.aws_lambda.SlackRequestHandler` — accepts `(event, context)`, returns API Gateway response
- **App factory:** `create_app()` in `app.py` — returns Bolt App; use `process_before_response=True` for Lambda
- **Backend:** S3 `control-monkey-tf-states`, key `sidekick-staging/sidekick-staging.tfstate`

### Files to Reference

| File | Purpose |
| ---- | ------- |
| `infra/terraform/staging/main.tf` | AgentCore module |
| `infra/terraform/staging/outputs.tf` | vpc_id, subnet_ids, security_group_id |
| `sidekick-slack-bot/app.py` | Bolt app, create_app() |
| `sidekick-slack-bot/webhook_server.py` | Jira webhook Starlette app |
| `sidekick-slack-bot/tools/jira/webhook_handler.py` | handle_jira_webhook_request |
| `sidekick-slack-bot/config/settings.py` | Env vars |
| `sidekick-slack-bot/requirements.txt` | Dependencies |

### Technical Decisions

- **Package:** Docker image (not zip). Build sidekick-slack-bot container, push to ECR, Lambda uses `image_uri`.
- **VPC:** Use Terraform `data` sources to discover staging VPC/subnets (e.g. `data "aws_vpc"`, `data "aws_subnets"` with tags, or `module.bedrock_agentcore` outputs). No hardcoded IDs.
- **Single Lambda:** One function handles Slack + Jira; path-based routing in handler
- **Bolt:** `App(process_before_response=True)` for Lambda 3s ack

### SSM Parameters

Lambda environment variables reference these SSM paths (create manually or via Terraform before first deploy):

| SSM Path | Purpose |
| -------- | ------- |
| `/staging/sidekick/slack-bot-token` | Slack Bot token (OAuth) |
| `/staging/sidekick/slack-signing-secret` | Slack signing secret for HTTP verification |
| `/staging/sidekick/jira-url` | Jira base URL |
| `/staging/sidekick/jira-email` | Jira API user email |
| `/staging/sidekick/jira-api-token` | Jira API token (also used for Confluence when enabled) |
| `/staging/sidekick/confluence-url` | Confluence base URL (only if confluence_enabled) |

Lambda `environment` block uses `aws_ssm_parameter.*.value` or dynamic reference `{{resolve:ssm:/path:1}}` for secrets.

---

## Implementation Plan

### Logic Spec (Dependency Order)

Tasks are ordered by dependency—implement in sequence. Lower-numbered tasks have no dependencies on higher-numbered ones.

```
Phase 1: App foundation (no infra deps)
  1. Config ─────────────────────────────────────────────────────────┐
  2. Bolt app (needs 1) ──────────────────────────────────────────────┤
  3. Lambda handler (needs 2) ────────────────────────────────────────┤
                                                                       │
Phase 2: Terraform foundation (parallel to Phase 1)                     │
  4. VPC data, IAM role, ECR repo ──────────────────────────────────────┤
                                                                       │
Phase 3: Container (needs 3, 4)                                        │
  5. Dockerfile ───────────────────────────────────────────────────────┤
                                                                       │
Phase 4: Lambda + API (needs 4, 5)                                     │
  6. Lambda function ─────────────────────────────────────────────────┤
  7. API Gateway + routes ────────────────────────────────────────────┤
  8. Outputs (needs 7) ────────────────────────────────────────────────┤
                                                                       │
Phase 5: CI/CD + docs (needs 5, 8)                                     │
  9. GitHub workflows ─────────────────────────────────────────────────┘
 10. Post-deploy docs
```

### Tasks

- [x] **Task 1:** Add SLACK_SIGNING_SECRET to config
  - File: `sidekick-slack-bot/config/settings.py`
  - Action: Add `SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET", "")`
  - File: `sidekick-slack-bot/.env.example`
  - Action: Add `# SLACK_SIGNING_SECRET=... (required for Lambda/HTTP mode)`
  - Depends on: none

- [x] **Task 2:** Adapt Bolt app for Lambda (signing secret, process_before_response)
  - File: `sidekick-slack-bot/app.py`
  - Action: Add `SLACK_SIGNING_SECRET` to config; modify `create_app()` to accept `process_before_response=True` when `LAMBDA_TASK_ROOT` env is set; use `App(signing_secret=..., process_before_response=True)` for Lambda
  - Notes: Socket Mode uses SLACK_APP_TOKEN; HTTP mode uses SLACK_SIGNING_SECRET. Keep both in settings.
  - Depends on: Task 1

- [x] **Task 3:** Create Lambda handler module for unified Slack + Jira routing
  - File: `sidekick-slack-bot/lambda_handler.py` (NEW)
  - Action: Create `handler(event, context)` that:
    - Reads `requestContext.http.path` from API Gateway HTTP API v2 event
    - **Normalize path:** Strip stage prefix if present (e.g. `/default/slack/events` → `/slack/events`)
    - If path in (`/slack/events`, `/slack/interactions`, `/slack/shortcuts`) → dispatch to Bolt SlackRequestHandler
    - If path == `/jira/webhook` → call `handle_jira_webhook_request` with Starlette Request built from event
    - Return API Gateway HTTP API v2 format `{statusCode, headers, body}`
  - Notes: Bolt handler expects `requestContext.http.method`; Jira handler is async—use `asyncio.run()` or sync wrapper
  - Depends on: Task 2

- [x] **Task 4:** Add Terraform foundation (VPC, IAM, ECR, variable)
  - File: `infra/terraform/staging/lambda_slack_bot.tf` (NEW), `infra/terraform/staging/variables.tf` (NEW or append)
  - Action:
    - **Variable:** Add `slack_bot_image_tag` (string, default `"latest"`) for deploy workflow
    - **VPC:** Use `module.bedrock_agentcore.vpc_id`, `module.bedrock_agentcore.subnet_ids`, `module.bedrock_agentcore.security_group_id` (no data sources; module outputs sufficient)
    - **IAM:** Create `aws_iam_role`, `aws_iam_role_policy_attachment` for `AWSLambdaVPCAccessExecutionRole`, custom policy for `bedrock-agentcore:*`, `logs:*`, `ssm:GetParameters`
    - **ECR:** Create `aws_ecr_repository` for sidekick-slack-bot
  - Notes: VPC config from module outputs; no hardcoded IDs.
  - Depends on: none

- [x] **Task 5:** Create Dockerfile for sidekick-slack-bot
  - File: `sidekick-slack-bot/Dockerfile` (NEW)
  - Action: Use `public.ecr.aws/lambda/python:3.12` base; `pip install -r requirements.txt`; copy app. Handler configured in Lambda resource, not Dockerfile.
  - Notes: Lambda container images use AWS base; handler = `lambda_handler.handler`.
  - Depends on: Task 3

- [x] **Task 6:** Create Terraform Lambda function (Docker image)
  - File: `infra/terraform/staging/lambda_slack_bot.tf`
  - Action: Create `aws_lambda_function` resource:
    - `package_type = "Image"`
    - `image_uri` = `"${aws_ecr_repository.sidekick_slack_bot.repository_url}:${var.slack_bot_image_tag}"` (full ECR URI format)
    - `vpc_config` with `module.bedrock_agentcore.subnet_ids`, `module.bedrock_agentcore.security_group_id`
    - `handler = "lambda_handler.handler"`
    - `timeout = 60`, `memory_size = 512`
    - `environment`: AGENTCORE_MEMORY_ID, AWS_REGION, JIRA_PROJECT_KEY; secrets from SSM (see SSM Parameters section)
  - Depends on: Task 4, Task 5

- [x] **Task 7:** Create API Gateway HTTP API and routes
  - File: `infra/terraform/staging/lambda_slack_bot.tf`
  - Action: Create `aws_apigatewayv2_api`, `aws_apigatewayv2_integration`, `aws_apigatewayv2_route` for:
    - `POST /slack/events`, `POST /slack/interactions`, `POST /slack/shortcuts`, `POST /jira/webhook` → Lambda
  - Create `aws_lambda_permission` for API Gateway.
  - Depends on: Task 6

- [x] **Task 8:** Add outputs for Slack/Jira configuration
  - File: `infra/terraform/staging/outputs.tf`
  - Action: Add `slack_bot_api_url`, `jira_webhook_url` (api_endpoint + path)
  - Depends on: Task 7

- [x] **Task 9:** Add deployment workflows (CI/CD)
  - Reference: `https://github.com/CloudinaryLtd/captain-crash-lambda/tree/master/.github/workflows`
  - Files: `.github/workflows/pr_slack_bot_changes.yml`, `publish_slack_bot_master_image.yml`, `deploy_slack_bot_staging.yml`, `pr_slack_bot_terraform_changes.yml`
  - Action: Model on captain-crash: PR CI (build, test), publish master (Docker → ECR), deploy staging (Terraform apply with `slack_bot_image_tag`), PR Terraform plan. Draft image workflow deferred.
  - Notes: Use `GithubActionsSAM` for ECR, `ga-agentcore-deploy` for Terraform. Add `Makefile_slack_bot_ci_cd` for deploy target. (Variable `slack_bot_image_tag` defined in Task 4.)
  - Depends on: Task 5, Task 8

- [x] **Task 10:** Document post-deploy steps
  - File: `docs/deploy-slack-bot-staging.md` (NEW)
  - Action: Document: 1) Run `terraform apply` in staging, 2) Copy API URL to Slack app (Event Subscriptions, Interactivity), 3) Copy Jira webhook URL to Jira, 4) Set SSM params or env for secrets
  - Depends on: Task 8

---

## Acceptance Criteria

- [ ] **AC 1:** Given staging Terraform is applied, when `terraform output slack_bot_api_url` is run, then a valid HTTPS URL is returned.
- [ ] **AC 2a:** Given the Lambda handler is invoked with a valid Slack URL verification payload for `/slack/events`, when the handler runs, then it returns 200 with the challenge in the body. (Unit-testable.)
- [ ] **AC 2b:** Given the Lambda is deployed, when Slack sends a URL verification event to `/slack/events`, then the response returns within 3 seconds. (Manual/integration.)
- [ ] **AC 3:** Given the Lambda is deployed, when a user triggers a slash command or shortcut, then the Lambda processes it and responds in Slack.
- [ ] **AC 4:** Given the Lambda is deployed, when Jira POSTs to `/jira/webhook` with a valid Initiative status change, then the Lambda returns 200 and processes the notification.
- [ ] **AC 5:** Given the Lambda is in the staging VPC, when the Lambda calls Bedrock AgentCore Memory API, then the call succeeds (no timeout or network error).
- [ ] **AC 6:** Given the Lambda is deployed, when an invalid path is requested, then the Lambda returns 404 with a valid JSON body (e.g. `{"error": "Not found"}`).
- [ ] **AC 7:** Given the Terraform state exists, when `terraform plan` is run after no changes, then no changes are proposed.

---

## Additional Context

### Dependencies

- Staging Terraform must be applied (AgentCore + VPC)
- Slack app configured for Events API (Request URL = api_endpoint + /slack/events)
- Jira webhook URL configured in Jira
- Secrets in SSM or Terraform variables: SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET, JIRA_*, CONFLUENCE_*, AGENTCORE_MEMORY_ID

### Testing Strategy

- **Unit tests:** `sidekick-slack-bot/tests/lambda_handler/test_handler.py` — mock event/context for each path (`/slack/events`, `/slack/interactions`, `/slack/shortcuts`, `/jira/webhook`), 404 for unknown paths, path normalization (stage prefix stripped)
- **Manual:** Deploy to staging, trigger Slack command, send Jira webhook test
- **Integration:** Validate AgentCore Memory access from Lambda (check logs for success)

### Notes

- captain-crash-lambda: SAM template, Docker image, Secrets Manager, staging VPC. Sidekick uses Terraform + data for VPC.
- Private subnets require NAT Gateway for Slack/Jira/Confluence/Bedrock outbound; ensure staging VPC has NAT
- Lambda cold start ~2–5s; consider provisioned concurrency if latency critical

---

## File List

- sidekick-slack-bot/config/settings.py (modified)
- sidekick-slack-bot/.env.example (modified)
- sidekick-slack-bot/app.py (modified)
- sidekick-slack-bot/lambda_handler.py (new)
- sidekick-slack-bot/tests/lambda_handler/__init__.py (new)
- sidekick-slack-bot/tests/lambda_handler/test_handler.py (new)
- sidekick-slack-bot/Dockerfile (new)
- sidekick-slack-bot/.dockerignore (new)
- infra/terraform/staging/variables.tf (new)
- infra/terraform/staging/lambda_slack_bot.tf (new)
- infra/terraform/staging/outputs.tf (modified)
- .github/workflows/pr_slack_bot_changes.yml (new)
- .github/workflows/publish_slack_bot_master_image.yml (new)
- .github/workflows/deploy_slack_bot_staging.yml (new)
- .github/workflows/pr_slack_bot_terraform_changes.yml (new)
- docs/deploy-slack-bot-staging.md (new)
- _bmad-output/implementation-artifacts/sprint-status.yaml (modified)

## Change Log

- 2026-02-23: Implemented Lambda VPC staging deploy per tech spec. Added SLACK_SIGNING_SECRET, Bolt Lambda adaptation, unified handler, Terraform (ECR, IAM, Lambda, API Gateway), Dockerfile, CI/CD workflows, deploy docs.
- 2026-02-23: Code review fixes: (1) Optional Confluence env vars in Lambda via `confluence_enabled` variable; (2) Task 9/File List aligned—draft workflow deferred; (3) Lambda handler top-level try/except returns 500 on unhandled errors; (4) Deploy workflow prerequisite note; (5) Edge-case tests (base64 body, malformed JSON, missing requestContext, handler exception); (6) SSM pre-deploy warning in docs.
