locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  dns_label   = substr(replace("ig${var.cell_id}${var.env}", "-", ""), 0, 15)

  common_tags = merge(
    {
      integrena_cell_id      = var.cell_id
      integrena_tenancy_mode = var.tenancy_mode
      integrena_env          = var.env
      managed_by             = "opentofu"
      integrena_layer        = "L1-foundation"
    },
    var.freeform_tags
  )
}

data "oci_core_services" "all_oci_services" {
  filter {
    name   = "name"
    values = ["All .* Services In Oracle Services Network"]
    regex  = true
  }
}
