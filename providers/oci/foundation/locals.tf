locals {
  name_prefix = "integrena-${var.utility_id}-${var.env}"
  dns_label   = substr(replace("ig${var.utility_id}${var.env}", "-", ""), 0, 15)

  common_tags = merge(
    {
      integrena_utility_id = var.utility_id
      integrena_env        = var.env
      managed_by           = "opentofu"
      integrena_layer      = "L1-foundation"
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
