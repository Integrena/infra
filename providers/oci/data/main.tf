# -----------------------------------------------------------------------------
# L2 Stateful Data — OCI Database with PostgreSQL 16 HA & OCI Streaming
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "psql_secret_read" {
  compartment_id = var.compartment_id
  name           = "${local.name_prefix}-psql-secret-read"
  description    = "Least-privilege OCI Vault secret-bundle grant for ${local.name_prefix} PostgreSQL."

  statements = [
    "Allow service psql to read secret-bundles in compartment id ${var.compartment_id} where target.secret.id = '${var.psql_admin_password_secret_id}'",
  ]

  freeform_tags = local.common_tags
}

resource "oci_psql_db_system" "postgres" {
  compartment_id              = var.compartment_id
  display_name                = "${local.name_prefix}-pg16"
  db_version                  = "16"
  shape                       = var.psql_shape
  instance_count              = var.psql_instance_count
  instance_ocpu_count         = var.psql_ocpu_count
  instance_memory_size_in_gbs = var.psql_memory_gbs

  network_details {
    subnet_id = var.private_data_subnet_id
    nsg_ids   = [var.postgres_nsg_id]
  }

  storage_details {
    is_regionally_durable = true
    system_type           = "OCI_OPTIMIZED_STORAGE"
  }

  credentials {
    username = var.psql_admin_username
    password_details {
      password_type  = "VAULT_SECRET"
      secret_id      = var.psql_admin_password_secret_id
      secret_version = var.psql_admin_password_secret_version
    }
  }

  management_policy {
    maintenance_window_start = "SUN 02:00"
    backup_policy {
      kind           = "DAILY"
      backup_start   = "01:00"
      retention_days = 35
    }
  }

  freeform_tags = local.common_tags

  depends_on = [oci_identity_policy.psql_secret_read]
}

data "oci_psql_db_system_connection_detail" "postgres" {
  db_system_id = oci_psql_db_system.postgres.id
}

resource "oci_streaming_stream_pool" "storm_bus" {
  compartment_id = var.compartment_id
  name           = "${local.name_prefix}-streams"

  custom_encryption_key {
    kms_key_id = var.kms_key_id
  }

  kafka_settings {
    auto_create_topics_enable = false
    log_retention_hours       = 168
    num_partitions            = 8
  }

  private_endpoint_settings {
    subnet_id = var.private_data_subnet_id
    nsg_ids   = [var.streaming_nsg_id]
  }

  freeform_tags = local.common_tags
}

resource "oci_streaming_stream" "cell_topics" {
  for_each           = local.streaming_topics
  name               = each.key
  stream_pool_id     = oci_streaming_stream_pool.storm_bus.id
  partitions         = each.value.partitions
  retention_in_hours = each.value.retention_in_hours
  freeform_tags      = local.common_tags
}
