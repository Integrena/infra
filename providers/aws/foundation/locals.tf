locals {
  name_prefix        = "integrena-${var.cell_id}-${var.env}"
  oidc_provider_host = replace(aws_eks_cluster.cell.identity[0].oidc[0].issuer, "https://", "")
  common_tags = merge(
    {
      "integrena.io/cell-id"      = var.cell_id
      "integrena.io/tenancy-mode" = var.tenancy_mode
      "integrena.io/env"          = var.env
      "integrena.io/managed-by"   = "opentofu"
      "integrena.io/layer"        = "L1-foundation"
    },
    var.tags
  )
}

data "aws_caller_identity" "current" {}
