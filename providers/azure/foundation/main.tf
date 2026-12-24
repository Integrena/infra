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

# -----------------------------------------------------------------------------
# 1. Private Virtual Network & Delegated Subnets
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

# -----------------------------------------------------------------------------
# 2. Azure Key Vault (Private Endpoint, RBAC, Purge Protection, 90d Soft Delete)
# -----------------------------------------------------------------------------
resource "azurerm_key_vault" "cell" {
  name                          = local.kv_name
  location                      = azurerm_resource_group.cell.location
  resource_group_name           = azurerm_resource_group.cell.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "standard"
  enable_rbac_authorization     = true
  purge_protection_enabled      = true
  soft_delete_retention_days    = 90
  public_network_access_enabled = false

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
  }

  tags = local.common_tags
}

resource "azurerm_private_dns_zone" "key_vault" {
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = azurerm_resource_group.cell.name
  tags                = local.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "key_vault" {
  name                  = "link-kv-${local.name_prefix}"
  private_dns_zone_name = azurerm_private_dns_zone.key_vault.name
  resource_group_name   = azurerm_resource_group.cell.name
  virtual_network_id    = azurerm_virtual_network.cell.id
}

resource "azurerm_private_endpoint" "key_vault" {
  name                = "pe-kv-${local.name_prefix}"
  location            = azurerm_resource_group.cell.location
  resource_group_name = azurerm_resource_group.cell.name
  subnet_id           = azurerm_subnet.private_endpoints.id

  private_service_connection {
    name                           = "psc-kv-${local.name_prefix}"
    private_connection_resource_id = azurerm_key_vault.cell.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "kv-dns-zone-group"
    private_dns_zone_ids = [azurerm_private_dns_zone.key_vault.id]
  }

  tags = local.common_tags
}

# -----------------------------------------------------------------------------
# 3. Private AKS Cluster + Dedicated User Workload Node Pool + Optional Argo CD
# -----------------------------------------------------------------------------
resource "azurerm_kubernetes_cluster" "cell" {
  name                              = "aks-${local.name_prefix}"
  location                          = azurerm_resource_group.cell.location
  resource_group_name               = azurerm_resource_group.cell.name
  dns_prefix                        = local.name_prefix
  kubernetes_version                = var.kubernetes_version
  private_cluster_enabled           = true
  oidc_issuer_enabled               = true
  workload_identity_enabled         = true
  role_based_access_control_enabled = true
  local_account_disabled            = true
  azure_policy_enabled              = true

  default_node_pool {
    name                         = "system"
    node_count                   = 2
    vm_size                      = "Standard_D4s_v5"
    vnet_subnet_id               = azurerm_subnet.aks.id
    temporary_name_for_rotation  = "systemrot"
    only_critical_addons_enabled = true
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin = "azure"
    network_policy = "azure"
  }

  tags = local.common_tags
}

resource "azurerm_kubernetes_cluster_node_pool" "workloads" {
  name                  = "workloads"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.cell.id
  mode                  = "User"
  vm_size               = "Standard_D4s_v5"
  auto_scaling_enabled  = true
  min_count             = 2
  max_count             = 10
  vnet_subnet_id        = azurerm_subnet.aks.id
  zones                 = ["1", "2", "3"]
  tags                  = local.common_tags
}

resource "helm_release" "argocd" {
  count            = var.bootstrap_argocd ? 1 : 0
  name             = "argocd"
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  version          = var.argocd_chart_version
  namespace        = "argocd"
  create_namespace = true
  atomic           = true
  wait             = true
  values           = [file("${path.module}/../../../gitops/argocd/argocd-values.yaml")]

  depends_on = [azurerm_kubernetes_cluster_node_pool.workloads]
}
