locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  common_tags = merge(
    {
      "integrena.io/cell-id"      = var.cell_id
      "integrena.io/tenancy-mode" = var.tenancy_mode
      "integrena.io/env"          = var.env
      "integrena.io/managed-by"   = "opentofu"
      "integrena.io/layer"        = "L2-stateful-data"
    },
    var.tags
  )
}

data "aws_caller_identity" "current" {}
