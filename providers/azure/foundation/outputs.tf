output "foundation_context" {
  description = "L1 Foundation outputs consumed declaratively by L2 providers/azure/data via Terragrunt dependency."
  value = {
    cell_id                     = var.cell_id
    tenancy_mode                = var.tenancy_mode
    resource_group_name         = azurerm_resource_group.cell.name
    location                    = azurerm_resource_group.cell.location
    virtual_network_id          = azurerm_virtual_network.cell.id
    private_endpoints_subnet_id = azurerm_subnet.private_endpoints.id
    postgres_subnet_id          = azurerm_subnet.postgres.id
    cluster_name                = azurerm_kubernetes_cluster.cell.name
  }
}

output "secret_store_config" {
  description = "External Secrets Operator (ESO) backend metadata for Azure Key Vault."
  value = {
    provider         = "azure"
    vault_uri        = azurerm_key_vault.cell.vault_uri
    tenant_id        = data.azurerm_client_config.current.tenant_id
    secret_store_ref = "cell-secret-store"
  }
}

output "gitops_bootstrap_info" {
  description = "Per-Customer In-Cluster Flux CD v2 deployment status."
  value = {
    engine        = "flux"
    bootstrapped  = var.bootstrap_flux
    namespace     = "flux-system"
    chart_version = var.flux_chart_version
  }
}
