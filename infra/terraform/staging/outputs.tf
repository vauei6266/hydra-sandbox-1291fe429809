################################################################################
# AgentCore Outputs
################################################################################

output "agentcore_runtime_id" {
  description = "The ID of the AgentCore Runtime"
  value       = module.bedrock_agentcore.agentcore_runtime_id
}

output "agentcore_runtime_name" {
  description = "The name of the AgentCore Runtime"
  value       = module.bedrock_agentcore.agentcore_runtime_name
}

output "agentcore_memory_id" {
  description = "The ID of the AgentCore Memory resource"
  value       = module.bedrock_agentcore.agentcore_memory_id
}

output "iam_role_arn" {
  description = "The ARN of the AgentCore execution IAM role"
  value       = module.bedrock_agentcore.iam_role_arn
}

output "iam_role_name" {
  description = "The name of the AgentCore execution IAM role"
  value       = module.bedrock_agentcore.iam_role_name
}

output "security_group_id" {
  description = "The ID of the AgentCore security group"
  value       = module.bedrock_agentcore.security_group_id
}

output "vpc_id" {
  description = "The VPC ID where AgentCore is deployed"
  value       = module.bedrock_agentcore.vpc_id
}

output "subnet_ids" {
  description = "The subnet IDs used for AgentCore deployment"
  value       = module.bedrock_agentcore.subnet_ids
}

output "ecr_repository_url" {
  description = "The URL of the ECR repository"
  value       = module.bedrock_agentcore.ecr_repository_url
}

output "subnet_filtering_info" {
  description = "Information about subnet filtering for AgentCore deployment"
  value       = module.bedrock_agentcore.subnet_filtering_info
}

################################################################################
# Slack Bot Outputs
################################################################################

output "slack_bot_api_url" {
  description = "API Gateway base URL for Slack Events API and Interactivity"
  value       = "${aws_apigatewayv2_stage.default.invoke_url}/"
}

output "jira_webhook_url" {
  description = "Jira webhook URL (POST to this for Initiative status changes)"
  value       = "${aws_apigatewayv2_stage.default.invoke_url}/jira/webhook"
}
