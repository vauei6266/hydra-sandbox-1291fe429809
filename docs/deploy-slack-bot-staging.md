# Deploy Sidekick Slack Bot to Staging (Lambda in VPC)

This guide covers deploying the sidekick Slack bot to AWS Lambda in the staging VPC, with API Gateway for Slack Events API and Jira webhooks.

## Prerequisites

- Staging Terraform applied (AgentCore + VPC)
- Slack app configured for Events API (Request URL will be set post-deploy)
- Jira webhook configuration ready
- AWS credentials with access to staging (e.g. `ga-agentcore-deploy` role)

## 1. Create SSM Parameters (Required Before Terraform)

**Important:** Terraform will fail if these parameters do not exist. Create them in AWS Systems Manager (Parameter Store) before running `terraform plan` or `terraform apply`.

| SSM Path | Purpose |
| -------- | ------- |
| `/staging/sidekick/slack-bot-token` | Slack Bot token (OAuth) |
| `/staging/sidekick/slack-signing-secret` | Slack signing secret for HTTP verification |
| `/staging/sidekick/jira-url` | Jira base URL |
| `/staging/sidekick/jira-email` | Jira API user email |
| `/staging/sidekick/jira-api-token` | Jira API token (also used for Confluence) |
| `/staging/sidekick/confluence-url` | Confluence base URL (confluence_enabled=true by default) |

## 2. Bootstrap ECR (First Deploy Only)

On first deploy, create the ECR repository before pushing an image:

```bash
cd infra/terraform/staging
terraform init
terraform apply -target=aws_ecr_repository.sidekick_slack_bot -auto-approve
```

## 3. Build and Push Docker Image (GitHub Actions)

Run the **Publish Slack Bot Image (Master)** workflow: push to `master` with changes in `sidekick-slack-bot/`, or trigger it manually from the Actions tab. This builds the Docker image and pushes it to ECR.

## 4. Run Terraform Apply

```bash
cd infra/terraform/staging
terraform apply -auto-approve -var="slack_bot_image_tag=latest"
```

Or use the GitHub Actions workflow: run `Deploy Slack Bot to Staging` manually.

## 5. Configure Slack App

1. Copy the API URL:
   ```bash
   terraform output slack_bot_api_url
   ```

2. In Slack App settings:
   - **Event Subscriptions** → Request URL: `{api_url}slack/events`
   - **Interactivity & Shortcuts** → Request URL: `{api_url}slack/interactions` (or `/slack/shortcuts` as needed)
   - Enable the events and shortcuts your app uses

## 6. Configure Jira Webhook

1. Copy the Jira webhook URL:
   ```bash
   terraform output jira_webhook_url
   ```

2. In Jira: **Settings** → **System** → **WebHooks** → Create webhook:
   - URL: value from above
   - Events: Issue updated
   - JQL: `project = AIPO AND issuetype = Initiative`

## 7. Verify Deployment

- **Slack URL verification:** Slack will send a `url_verification` challenge to `/slack/events`; the Lambda should return 200 with the challenge in the body.
- **Slash command:** Trigger a slash command in Slack; the Lambda should process it.
- **Jira webhook:** Change an AIPO Initiative status; the Lambda should receive the webhook and process the notification.

## CI/CD Summary

| Workflow | Trigger | Purpose |
| -------- | ------- | ------- |
| PR - Slack Bot Changes | PR touching `sidekick-slack-bot/` | Build and test |
| Publish Slack Bot Image (Master) | Push to master (slack bot changes) | Build Docker, push to ECR |
| Deploy Slack Bot to Staging | Manual | Terraform apply |
| PR - Slack Bot Terraform | PR touching `infra/terraform/staging/` | Terraform plan |
