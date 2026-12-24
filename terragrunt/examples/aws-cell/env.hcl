# Example single-tenant utility environment metadata consumed by terragrunt/root.hcl
locals {
  utility_id = "acme-power"
  env        = "prod"
  tier       = "t2-mid"
  cloud      = "aws"
  region     = "us-east-1"
}
