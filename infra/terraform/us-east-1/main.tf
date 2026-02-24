################################################################################
# Bedrock AgentCore Module
################################################################################

module "bedrock_agentcore" {
  source = "git@github.com:CloudinaryLtd/devops.git//infra/modules/cld_bedrock_agentcore?ref=master"

  # Core Configuration
  app_name    = local.app_name
  region      = local.region
  environment = local.environment

  # Memory Configuration
#   memory_event_expiry_days = var.memory_event_expiry_days

#   # IAM Configuration
#   iam_inline_policy    = var.iam_inline_policy
#   iam_managed_policies = var.iam_managed_policies

  # Optional: Override default VPC/Subnet discovery tags if needed
  # vpc_tags = {
  #   Region      = data.aws_region.current.region
  #   Environment = var.environment
  #   Type        = "main"
  # }

  # Optional: Override default subnet discovery tags if needed
  # subnet_tags = {
  #   Type        = "microservice"
  #   Access      = "private-nat"
  #   Environment = var.environment
  # }

  # Pass guardrail configuration to the agent runtime
  additional_environment_variables = merge(
    {
      LOG_LEVEL = "INFO"
    }
  )
}

# Note: The guardrail module must be created before the agentcore module
# since we reference its outputs
