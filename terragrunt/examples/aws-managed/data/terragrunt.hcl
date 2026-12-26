# L2 Stateful Data stack (isolated state: acme-power/prod/examples/aws-managed/data/terraform.tfstate)
# Depends declaratively on L1 foundation outputs — can be upgraded without touching VPC/EKS state.
include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/providers/aws/data"
}

dependency "foundation" {
  config_path = "../foundation"

  mock_outputs = {
    foundation_context = {
      vpc_id                         = "vpc-00000000"
      private_data_subnet_ids        = ["subnet-00000001", "subnet-00000002"]
      kms_key_arn                    = "arn:aws:kms:us-east-1:000000000000:key/mock"
      cluster_name                   = "integrena-acme-power-prod-eks"
      eks_cluster_security_group_ids = ["sg-00000001"]
      oidc_provider_arn              = "arn:aws:iam::000000000000:oidc-provider/oidc.eks.us-east-1.amazonaws.com/id/MOCK"
      oidc_provider_host             = "oidc.eks.us-east-1.amazonaws.com/id/MOCK"
    }
  }
  mock_outputs_allowed_terraform_commands = ["validate", "plan"]
}

inputs = {
  aws_region                     = "us-east-1"
  vpc_id                         = dependency.foundation.outputs.foundation_context.vpc_id
  private_data_subnet_ids        = dependency.foundation.outputs.foundation_context.private_data_subnet_ids
  kms_key_arn                    = dependency.foundation.outputs.foundation_context.kms_key_arn
  cluster_name                   = dependency.foundation.outputs.foundation_context.cluster_name
  eks_cluster_security_group_ids = dependency.foundation.outputs.foundation_context.eks_cluster_security_group_ids
  oidc_provider_arn              = dependency.foundation.outputs.foundation_context.oidc_provider_arn
  oidc_provider_host             = dependency.foundation.outputs.foundation_context.oidc_provider_host
}
