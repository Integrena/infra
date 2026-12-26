output "foundation_context" {
  description = "L1 Foundation outputs consumed declaratively by L2 providers/aws/data via Terragrunt dependency."
  value = {
    cell_id                        = var.cell_id
    tenancy_mode                   = var.tenancy_mode
    vpc_id                         = aws_vpc.cell.id
    private_data_subnet_ids        = aws_subnet.private_data[*].id
    kms_key_arn                    = aws_kms_key.cell.arn
    cluster_name                   = aws_eks_cluster.cell.name
    eks_cluster_security_group_ids = [aws_security_group.eks_cluster.id, aws_eks_cluster.cell.vpc_config[0].cluster_security_group_id]
    oidc_provider_arn              = aws_iam_openid_connect_provider.eks.arn
    oidc_provider_host             = local.oidc_provider_host
  }
}

output "secret_store_config" {
  description = "External Secrets Operator (ESO) backend metadata for AWS Secrets Manager."
  value = {
    provider         = "aws"
    region           = var.aws_region
    kms_key_arn      = aws_kms_key.cell.arn
    eso_role_arn     = aws_iam_role.eso.arn
    secret_store_ref = "cell-secret-store"
  }
}

output "network_routing" {
  description = "Private VPC routing hooks for customer Transit Gateway / Firewall egress integration."
  value = {
    vpc_id                 = aws_vpc.cell.id
    private_route_table_id = aws_route_table.private.id
    s3_vpc_endpoint_id     = aws_vpc_endpoint.s3.id
  }
}

output "gitops_bootstrap_info" {
  description = "Per-Customer In-Cluster Flux CD v2 deployment status."
  value = {
    engine        = "flux"
    bootstrapped  = var.bootstrap_flux
    namespace     = "flux-system"
    chart_version = var.flux_chart_version
  }
}
