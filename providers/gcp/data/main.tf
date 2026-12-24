locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  common_labels = merge(
    {
      integrena_cell_id      = var.cell_id
      integrena_tenancy_mode = var.tenancy_mode
      integrena_env          = var.env
      managed_by             = "opentofu"
      integrena_layer        = "l2_stateful_data"
    },
    var.labels
  )
}

# -----------------------------------------------------------------------------
# 1. GCS Medallion Bucket (WORM Bucket Lock + CMEK + Uniform Access + No Public)
# -----------------------------------------------------------------------------
resource "google_storage_bucket" "data" {
  name                        = "${local.name_prefix}-data-${var.project_id}"
  project                     = var.project_id
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }

  encryption {
    default_kms_key_name = var.kms_crypto_key_id
  }

  retention_policy {
    is_locked        = true
    retention_period = var.worm_retention_seconds
  }

  labels = local.common_labels
}

# -----------------------------------------------------------------------------
# 2. Data-Scoped Workload Identity Service Accounts (Batch Writer & API Reader)
# -----------------------------------------------------------------------------
resource "google_service_account" "batch_worker" {
  account_id   = trim(substr(replace("ig-${var.cell_id}-${var.env}-bat", "_", "-"), 0, 28), "-")
  display_name = "Batch worker GCS writer for ${local.name_prefix}"
  project      = var.project_id
}

resource "google_service_account_iam_member" "batch_worker_workload_identity" {
  service_account_id = google_service_account.batch_worker.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${var.cell_namespace}/${var.cell_release_name}-batch]"
}

resource "google_storage_bucket_iam_member" "batch_worker_bucket" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.batch_worker.email}"
}

resource "google_kms_crypto_key_iam_member" "batch_worker_kms" {
  crypto_key_id = var.kms_crypto_key_id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_service_account.batch_worker.email}"
}

resource "google_service_account" "api_readonly" {
  account_id   = trim(substr(replace("ig-${var.cell_id}-${var.env}-api", "_", "-"), 0, 28), "-")
  display_name = "Ops API GCS quarantine reader for ${local.name_prefix}"
  project      = var.project_id
}

resource "google_service_account_iam_member" "api_readonly_workload_identity" {
  service_account_id = google_service_account.api_readonly.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${var.cell_namespace}/${var.cell_release_name}-api]"
}

resource "google_storage_bucket_iam_member" "api_readonly_bucket" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.api_readonly.email}"
}

resource "google_kms_crypto_key_iam_member" "api_readonly_kms" {
  crypto_key_id = var.kms_crypto_key_id
  role          = "roles/cloudkms.cryptoKeyDecrypter"
  member        = "serviceAccount:${google_service_account.api_readonly.email}"
}

# -----------------------------------------------------------------------------
# 3. Cloud SQL PostgreSQL 16 HA (Private IP Only, TLS Required, PITR, CMEK)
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
