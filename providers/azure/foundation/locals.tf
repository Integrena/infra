locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  kv_name     = substr(replace("kv-${var.cell_id}-${var.env}", "_", "-"), 0, 24)
  common_tags = merge(
    {
      "integrena_cell_id"      = var.cell_id
      "integrena_tenancy_mode" = var.tenancy_mode
      "integrena_env"          = var.env
      "managed_by"             = "opentofu"
      "integrena_layer"        = "L1-foundation"
    },
    var.tags
  )
}

data "azurerm_client_config" "current" {}

resource "azurerm_resource_group" "cell" {
  name     = "rg-${local.name_prefix}"
  location = var.location
  tags     = local.common_tags
}
