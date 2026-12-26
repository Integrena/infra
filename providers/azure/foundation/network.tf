# -----------------------------------------------------------------------------
# L1 Foundation — Private Virtual Network & Delegated Subnets
# -----------------------------------------------------------------------------
resource "azurerm_virtual_network" "cell" {
  name                = "vnet-${local.name_prefix}"
  address_space       = [var.vnet_cidr]
  location            = azurerm_resource_group.cell.location
  resource_group_name = azurerm_resource_group.cell.name
  tags                = local.common_tags
}

resource "azurerm_subnet" "aks" {
  name                 = "snet-aks"
  resource_group_name  = azurerm_resource_group.cell.name
  virtual_network_name = azurerm_virtual_network.cell.name
  address_prefixes     = [cidrsubnet(var.vnet_cidr, 4, 0)]
}

resource "azurerm_subnet" "private_endpoints" {
  name                 = "snet-private-endpoints"
  resource_group_name  = azurerm_resource_group.cell.name
  virtual_network_name = azurerm_virtual_network.cell.name
  address_prefixes     = [cidrsubnet(var.vnet_cidr, 4, 4)]
}

resource "azurerm_subnet" "postgres" {
  name                 = "snet-postgres"
  resource_group_name  = azurerm_resource_group.cell.name
  virtual_network_name = azurerm_virtual_network.cell.name
  address_prefixes     = [cidrsubnet(var.vnet_cidr, 4, 8)]

  delegation {
    name = "postgres-flexible-delegation"
    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action",
      ]
    }
  }
}
