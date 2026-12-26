locals {
  name_prefix  = "integrena-${var.cell_id}-${var.env}"
  storage_name = substr(replace("ig${var.cell_id}${var.env}data", "-", ""), 0, 24)
  common_tags = merge(
    {
      "integrena_cell_id"      = var.cell_id
      "integrena_tenancy_mode" = var.tenancy_mode
      "integrena_env"          = var.env
      "managed_by"             = "opentofu"
      "integrena_layer"        = "L2-stateful-data"
    },
    var.tags
  )
}
