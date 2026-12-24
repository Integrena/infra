output "cell_endpoints" {
  description = "Standardized cloud-agnostic endpoint contract consumed by charts/integrena-cell."
  value = {
    cluster_name            = var.cluster_name
    postgres_host           = azurerm_postgresql_flexible_server.postgres.fqdn
    postgres_port           = 5432
    kafka_bootstrap_servers = "${azurerm_eventhub_namespace.storm_bus.name}.servicebus.windows.net:9093"
    object_store_scheme     = "azblob"
    object_store_endpoint   = azurerm_storage_account.data.primary_blob_endpoint
    object_store_bucket     = azurerm_storage_container.medallion.name
    object_store_allow_http = false
  }
}

output "data_security_outputs" {
  description = "L2 data-layer storage and Event Hubs identifiers."
  value = {
    storage_account_id    = azurerm_storage_account.data.id
    eventhub_namespace_id = azurerm_eventhub_namespace.storm_bus.id
  }
}
