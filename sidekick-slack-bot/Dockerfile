# Sidekick Slack Bot - Lambda container image
# Handler configured in Terraform: lambda_handler.handler
FROM public.ecr.aws/lambda/python:3.12

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Lambda handler is lambda_handler.handler (set in Terraform)
# CMD is overridden by Lambda resource configuration
