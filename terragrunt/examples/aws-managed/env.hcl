# Example cell environment metadata consumed by terragrunt/root.hcl
# Set tenancy_mode = "multi_tenant" for shared tenant-pool cells.
locals {
  cell_id      = "acme-power"
  tenancy_mode = "dedicated"
  env          = "prod"
  tier         = "t2-mid"
  cloud        = "aws"
  region       = "us-east-1"
}
