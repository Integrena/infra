locals {
  name_prefix        = "integrena-${var.utility_id}-${var.env}"
  oidc_provider_host = replace(aws_eks_cluster.cell.identity[0].oidc[0].issuer, "https://", "")
  common_tags = merge(
    {
      "integrena.io/utility-id" = var.utility_id
      "integrena.io/env"        = var.env
      "integrena.io/managed-by" = "opentofu"
      "integrena.io/layer"      = "stateful-cell-infra"
    },
    var.tags
  )
}

data "aws_caller_identity" "current" {}
