# -----------------------------------------------------------------------------
# L2 Data — Cloud SQL PostgreSQL 16 HA (Private IP Only, TLS Required, PITR, CMEK)
# -----------------------------------------------------------------------------
resource "google_sql_database_instance" "postgres" {
  name                = "${local.name_prefix}-pg16"
  project             = var.project_id
  region              = var.region
  database_version    = "POSTGRES_16"
  encryption_key_name = var.kms_crypto_key_id
  deletion_protection = true

  settings {
    tier              = "db-custom-4-16384"
    availability_type = "REGIONAL"
    disk_autoresize   = true

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.vpc_network_id
      ssl_mode        = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 35
      }
    }

    database_flags {
      name  = "log_connections"
      value = "on"
    }

    database_flags {
      name  = "log_disconnections"
      value = "on"
    }

    database_flags {
      name  = "log_checkpoints"
      value = "on"
    }

    database_flags {
      name  = "log_lock_waits"
      value = "on"
    }

    database_flags {
      name  = "log_min_duration_statement"
      value = "1000"
    }

    user_labels = local.common_labels
  }
}

resource "google_sql_database" "integrena" {
  name     = "integrena"
  project  = var.project_id
  instance = google_sql_database_instance.postgres.name
}
