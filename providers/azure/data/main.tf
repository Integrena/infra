locals {
  name_prefix  = "integrena-${var.utility_id}-${var.env}"
  storage_name = substr(replace("ig${var.utility_id}${var.env}data", "-", ""), 0, 24)
  common_tags = merge(
    {
      "integrena_utility_id" = var.utility_id
      "integrena_env"        = var.env
      "managed_by"           = "opentofu"
      "integrena_layer"      = "L2-stateful-data"
    },
    var.tags
  )

  # Canonical topic contract: integrena/solutions/energy/.../contracts/queues.py (UtilityTopic)
  # and pubsub.topics.dlq_topic_for (DLQ topics retained 30 days for forensic replay).
  eventhub_topics = {
    "energy.outages.realtime" = {
      partition_count   = 16
      message_retention = 7
    }
    "energy.outages.realtime.dlq" = {
      partition_count   = 8
      message_retention = 30
    }
    "energy.commands.inbound" = {
      partition_count   = 8
      message_retention = 7
    }
    "energy.commands.inbound.dlq" = {
      partition_count   = 4
      message_retention = 30
    }
    "energy.hes.command_responses" = {
      partition_count   = 8
      message_retention = 7
    }
    "energy.hes.command_responses.dlq" = {
      partition_count   = 4
      message_retention = 30
    }
  }
}

# -----------------------------------------------------------------------------
# 1. ADLS Gen2 Storage Account (Private Endpoint, TLS 1.2+, Double Encryption, WORM)
# -----------------------------------------------------------------------------
resource "azurerm_storage_account" "data" {
  name                              = local.storage_name
  resource_group_name               = var.resource_group_name
  location                          = var.location
  account_tier                      = "Standard"
  account_replication_type          = "ZRS"
  min_tls_version                   = "TLS1_2"
  https_traffic_only_enabled        = true
  infrastructure_encryption_enabled = true
  allow_nested_items_to_be_public   = false
  public_network_access_enabled     = false
  shared_access_key_enabled         = false

  network_rules {
    default_action = "Deny"
    bypass         = ["AzureServices"]
  }

  blob_properties {
    versioning_enabled = true
    delete_retention_policy {
      days = 30
    }
  }

  immutability_policy {
    allow_protected_append_writes = true
    state                         = "Unlocked"
    period_since_creation_in_days = var.worm_retention_days
  }

  tags = local.common_tags
}

resource "azurerm_storage_container" "medallion" {
  name                  = "integrena-data"
  storage_account_id    = azurerm_storage_account.data.id
  container_access_type = "private"
}

resource "azurerm_private_dns_zone" "storage_blob" {
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = var.resource_group_name
  tags                = local.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "storage_blob" {
  name                  = "link-blob-${local.name_prefix}"
  private_dns_zone_name = azurerm_private_dns_zone.storage_blob.name
  resource_group_name   = var.resource_group_name
  virtual_network_id    = var.virtual_network_id
}

resource "azurerm_private_endpoint" "storage_blob" {
  name                = "pe-blob-${local.name_prefix}"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = var.private_endpoints_subnet_id

  private_service_connection {
    name                           = "psc-blob-${local.name_prefix}"
    private_connection_resource_id = azurerm_storage_account.data.id
    subresource_names              = ["blob"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "blob-dns-zone-group"
    private_dns_zone_ids = [azurerm_private_dns_zone.storage_blob.id]
  }

  tags = local.common_tags
}

# -----------------------------------------------------------------------------
# 2. Azure Database for PostgreSQL 16 Flexible Server (Private VNet + ZoneRedundant HA)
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

# -----------------------------------------------------------------------------
# 3. Azure Event Hubs (Kafka Wire Protocol API, Private Only, TLS 1.2+)
# -----------------------------------------------------------------------------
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
  for_each          = local.eventhub_topics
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
