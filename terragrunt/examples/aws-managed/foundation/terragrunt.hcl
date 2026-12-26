# L1 Foundation stack (isolated state: acme-power/prod/examples/aws-managed/foundation/terraform.tfstate)
include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/providers/aws/foundation"
}

inputs = {
  aws_region         = "us-east-1"
  availability_zones = ["us-east-1a", "us-east-1b"]
  vpc_cidr           = "10.40.0.0/16"
  bootstrap_flux     = true
}
