# -----------------------------------------------------------------------------
# L2 Data — PostgreSQL 16 Flexible Server (Private VNet + ZoneRedundant HA)
# & Azure Event Hubs (Kafka Wire Protocol API, Private Only, TLS 1.2+)
# -----------------------------------------------------------------------------
resource "azurerm_private_dns_zone" "postgres" {
  name                = "${local.name_prefix}.postgres.database.azure.com"
  resource_group_name = var.resource_group_name
  tags                = local.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "link-postgres-${local.name_prefix}"
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  resource_group_name   = var.resource_group_name
  virtual_network_id    = var.virtual_network_id
}

resource "azurerm_postgresql_flexible_server" "postgres" {
  name                          = "pg-${local.name_prefix}"
  resource_group_name           = var.resource_group_name
  location                      = var.location
  version                       = "16"
  zone                          = "1"
  delegated_subnet_id           = var.postgres_subnet_id
  private_dns_zone_id           = azurerm_private_dns_zone.postgres.id
  public_network_access_enabled = false
  administrator_login           = "integrena_admin"
  administrator_password        = var.postgres_admin_password
  sku_name                      = var.postgres_sku_name
  storage_mb                    = 131072
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true

  high_availability {
    mode                      = "ZoneRedundant"
    standby_availability_zone = "2"
  }

  tags       = local.common_tags
  depends_on = [azurerm_private_dns_zone_virtual_network_link.postgres]
}

resource "azurerm_postgresql_flexible_server_configuration" "require_secure_transport" {
  name      = "require_secure_transport"
  server_id = azurerm_postgresql_flexible_server.postgres.id
  value     = "ON"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_connections" {
  name      = "log_connections"
  server_id = azurerm_postgresql_flexible_server.postgres.id
  value     = "ON"
}

resource "azurerm_eventhub_namespace" "storm_bus" {
  name                          = "evhns-${local.name_prefix}"
  location                      = var.location
  resource_group_name           = var.resource_group_name
  sku                           = "Premium"
  capacity                      = 1
  minimum_tls_version           = "1.2"
  public_network_access_enabled = false
  local_authentication_enabled  = false
  tags                          = local.common_tags
}

resource "azurerm_eventhub" "cell_topics" {
  for_each          = var.kafka_topics
  name              = each.key
  namespace_id      = azurerm_eventhub_namespace.storm_bus.id
  partition_count   = each.value.partition_count
  message_retention = each.value.message_retention
}

resource "azurerm_private_dns_zone" "eventhub" {
  name                = "privatelink.servicebus.windows.net"
  resource_group_name = var.resource_group_name
  tags                = local.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "eventhub" {
  name                  = "link-evh-${local.name_prefix}"
  private_dns_zone_name = azurerm_private_dns_zone.eventhub.name
  resource_group_name   = var.resource_group_name
  virtual_network_id    = var.virtual_network_id
}

resource "azurerm_private_endpoint" "eventhub" {
  name                = "pe-evh-${local.name_prefix}"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoints_subnet_id

  private_service_connection {
    name                           = "psc-evh-${local.name_prefix}"
    private_connection_resource_id = azurerm_eventhub_namespace.storm_bus.id
    subresource_names              = ["namespace"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "evh-dns-zone-group"
    private_dns_zone_ids = [azurerm_private_dns_zone.eventhub.id]
  }

  tags = local.common_tags
}
