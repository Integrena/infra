# AWS Pure-Kubernetes Mode:
# OpenTofu provisions ONLY L1 Cloud Substrate (VPC + KMS + Private EKS + Flux CD v2).
# Zero AWS RDS/MSK/S3 PaaS lock-in: Flux CD reconciles gitops/flux/data-services/
# (OpenBao + CloudNativePG + Strimzi Kafka + MinIO WORM) identically to GCP/Azure/OCI Pure-K8s
# and Private Data Center Air-Gap deployments.
include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/providers/aws/foundation"
}

inputs = {
  aws_region         = "us-east-1"
  availability_zones = ["us-east-1a", "us-east-1b"]
  vpc_cidr           = "10.42.0.0/16"
  bootstrap_flux     = true
}
