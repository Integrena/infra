# -----------------------------------------------------------------------------
# L1 Foundation — Private AKS Cluster, User Workload Pool & Flux CD v2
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

resource "helm_release" "flux2" {
  count            = var.bootstrap_flux ? 1 : 0
  name             = "flux2"
  repository       = "oci://ghcr.io/fluxcd-community/charts"
  chart            = "flux2"
  version          = var.flux_chart_version
  namespace        = "flux-system"
  create_namespace = true
  atomic           = true
  wait             = true
  values           = [file("${path.module}/../../../gitops/flux/install/flux-instance-values.yaml")]

  depends_on = [azurerm_kubernetes_cluster_node_pool.workloads]
}
