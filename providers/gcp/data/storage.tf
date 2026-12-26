# -----------------------------------------------------------------------------
# L2 Data — GCS Medallion Bucket (WORM Bucket Lock + CMEK + Uniform Access)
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
