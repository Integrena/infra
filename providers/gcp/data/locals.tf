locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  common_labels = merge(
    {
      integrena_cell_id      = var.cell_id
      integrena_tenancy_mode = var.tenancy_mode
      integrena_env          = var.env
      managed_by             = "opentofu"
      integrena_layer        = "l2_stateful_data"
    },
    var.labels
  )
}
