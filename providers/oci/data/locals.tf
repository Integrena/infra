locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"

  common_tags = merge(
    {
      integrena_cell_id      = var.cell_id
      integrena_tenancy_mode = var.tenancy_mode
      integrena_env          = var.env
      managed_by             = "opentofu"
      integrena_layer        = "L2-stateful-data"
    },
    var.freeform_tags
  )
}

data "oci_objectstorage_namespace" "cell" {
  compartment_id = var.compartment_id
}
