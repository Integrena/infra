locals {
  name_prefix = "integrena-${var.utility_id}-${var.env}"
  common_tags = merge(
    {
      "integrena.io/utility-id" = var.utility_id
      "integrena.io/env"        = var.env
      "integrena.io/managed-by" = "opentofu"
      "integrena.io/layer"      = "L2-stateful-data"
    },
    var.tags
  )
}

data "aws_caller_identity" "current" {}
