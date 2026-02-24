################################################################################
# Sidekick Slack Bot Lambda (VPC)
################################################################################
# Deploys the Slack bot as a Lambda function in the same staging VPC as AgentCore.
# Uses Docker image from ECR. API Gateway routes in separate file (Task 7).
################################################################################

# ECR repository for sidekick-slack-bot Docker image
resource "aws_ecr_repository" "sidekick_slack_bot" {
  name                 = "sidekick-slack-bot"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Name = "sidekick-slack-bot"
  }
}

# IAM role for Lambda execution
resource "aws_iam_role" "sidekick_slack_bot" {
  name = "sidekick-slack-bot-lambda"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

# VPC ENI and CloudWatch Logs (required for Lambda in VPC)
resource "aws_iam_role_policy_attachment" "sidekick_slack_bot_vpc" {
  role       = aws_iam_role.sidekick_slack_bot.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# Custom policy: Bedrock, SSM, CloudWatch Logs
resource "aws_iam_role_policy" "sidekick_slack_bot" {
  name = "sidekick-slack-bot"
  role = aws_iam_role.sidekick_slack_bot.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["bedrock-agent-runtime:InvokeAgent"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["ssm:GetParameters", "ssm:GetParameter"]
        Resource = "arn:aws:ssm:${local.region}:*:parameter/staging/sidekick/*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      }
    ]
  })
}

# SSM parameters for secrets (create manually before first deploy)
# Paths: /staging/sidekick/slack-bot-token, slack-signing-secret, jira-url, jira-email, jira-api-token, etc.
data "aws_ssm_parameter" "slack_bot_token" {
  name = "/staging/sidekick/slack-bot-token"
}

data "aws_ssm_parameter" "slack_signing_secret" {
  name = "/staging/sidekick/slack-signing-secret"
}

data "aws_ssm_parameter" "jira_url" {
  name = "/staging/sidekick/jira-url"
}

data "aws_ssm_parameter" "jira_email" {
  name = "/staging/sidekick/jira-email"
}

data "aws_ssm_parameter" "jira_api_token" {
  name = "/staging/sidekick/jira-api-token"
}

# Optional Confluence params (create SSM params only if confluence_enabled)
# Confluence uses Jira API token - same Atlassian token works for both
data "aws_ssm_parameter" "confluence_url" {
  count  = var.confluence_enabled ? 1 : 0
  name   = "/staging/sidekick/confluence-url"
}

# Lambda function (Docker image)
resource "aws_lambda_function" "sidekick_slack_bot" {
  function_name = "sidekick-slack-bot"
  role          = aws_iam_role.sidekick_slack_bot.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.sidekick_slack_bot.repository_url}:${var.slack_bot_image_tag}"
  handler       = "lambda_handler.handler"
  timeout       = 60
  memory_size   = 512

  vpc_config {
    subnet_ids         = module.bedrock_agentcore.subnet_ids
    security_group_ids  = [module.bedrock_agentcore.security_group_id]
  }

  environment {
    variables = merge(
      {
        AGENTCORE_MEMORY_ID  = module.bedrock_agentcore.agentcore_memory_id
        AWS_REGION           = local.region
        JIRA_PROJECT_KEY     = "AIPO"
        SLACK_BOT_TOKEN      = data.aws_ssm_parameter.slack_bot_token.value
        SLACK_SIGNING_SECRET  = data.aws_ssm_parameter.slack_signing_secret.value
        JIRA_BASE_URL        = data.aws_ssm_parameter.jira_url.value
        JIRA_USER_EMAIL      = data.aws_ssm_parameter.jira_email.value
        JIRA_API_TOKEN       = data.aws_ssm_parameter.jira_api_token.value
        LAMBDA_TASK_ROOT     = "/var/task"
      },
      var.confluence_enabled ? {
        CONFLUENCE_BASE_URL   = data.aws_ssm_parameter.confluence_url[0].value
        CONFLUENCE_USER_EMAIL = data.aws_ssm_parameter.jira_email.value
        CONFLUENCE_API_TOKEN  = data.aws_ssm_parameter.jira_api_token.value
      } : {}
    )
  }

  depends_on = [
    aws_iam_role_policy_attachment.sidekick_slack_bot_vpc,
    aws_iam_role_policy.sidekick_slack_bot,
  ]
}

################################################################################
# API Gateway HTTP API - Slack Events, Interactions, Shortcuts, Jira Webhook
################################################################################

resource "aws_apigatewayv2_api" "sidekick_slack_bot" {
  name          = "sidekick-slack-bot"
  protocol_type = "HTTP"
  description   = "Sidekick Slack bot + Jira webhook API"
}

resource "aws_apigatewayv2_integration" "sidekick_slack_bot" {
  api_id                 = aws_apigatewayv2_api.sidekick_slack_bot.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.sidekick_slack_bot.invoke_arn
  integration_method     = "POST"
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "slack_events" {
  api_id    = aws_apigatewayv2_api.sidekick_slack_bot.id
  route_key = "POST /slack/events"
  target    = "integrations/${aws_apigatewayv2_integration.sidekick_slack_bot.id}"
}

resource "aws_apigatewayv2_route" "slack_interactions" {
  api_id    = aws_apigatewayv2_api.sidekick_slack_bot.id
  route_key = "POST /slack/interactions"
  target    = "integrations/${aws_apigatewayv2_integration.sidekick_slack_bot.id}"
}

resource "aws_apigatewayv2_route" "slack_shortcuts" {
  api_id    = aws_apigatewayv2_api.sidekick_slack_bot.id
  route_key = "POST /slack/shortcuts"
  target    = "integrations/${aws_apigatewayv2_integration.sidekick_slack_bot.id}"
}

resource "aws_apigatewayv2_route" "jira_webhook" {
  api_id    = aws_apigatewayv2_api.sidekick_slack_bot.id
  route_key = "POST /jira/webhook"
  target    = "integrations/${aws_apigatewayv2_integration.sidekick_slack_bot.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.sidekick_slack_bot.id
  name        = "$default"
  auto_deploy = true
}

# Allow API Gateway to invoke Lambda
resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.sidekick_slack_bot.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.sidekick_slack_bot.execution_arn}/*/*"
}
