################################################################################
# Variables
################################################################################

variable "slack_bot_image_tag" {
  description = "Docker image tag for sidekick-slack-bot Lambda (used by deploy workflow)"
  type        = string
  default     = "latest"
}

variable "confluence_enabled" {
  description = "Enable Confluence integration (requires SSM param /staging/sidekick/confluence-url; uses Jira token)"
  type        = bool
  default     = true
}
