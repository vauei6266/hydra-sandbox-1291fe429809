# Sidekick staging infrastructure
terraform {
  required_version = ">= 1.2"
  backend "s3" {
    bucket         = "control-monkey-tf-states"
    key            = "sidekick-staging/sidekick-staging.tfstate"
    region         = "us-east-1"
    encrypt        = true
  }
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.19"
    }
  }
}

provider "aws" {
  # Provider configuration
  # Region can be set via AWS_REGION environment variable
  # or specified here:
  region = "us-east-1"

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Application = local.app_name
      Environment = local.environment
      Workspace   = terraform.workspace
    }
  }
}
