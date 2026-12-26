# -----------------------------------------------------------------------------
# L1 Foundation — Cloud KMS CMEK (90-day rotation) & ESO Workload Identity
# -----------------------------------------------------------------------------
resource "google_kms_key_ring" "cell" {
  name     = "${local.name_prefix}-keyring"
  project  = var.project_id
  location = var.region
}

resource "google_kms_crypto_key" "cell" {
  name            = "${local.name_prefix}-cmek"
  key_ring        = google_kms_key_ring.cell.id
  rotation_period = "7776000s" # 90 days

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_service_account" "eso" {
  account_id   = trim(substr(replace("ig-${var.cell_id}-${var.env}-eso", "_", "-"), 0, 28), "-")
  display_name = "ESO Secret Manager reader for ${local.name_prefix}"
  project      = var.project_id
}

resource "google_service_account_iam_member" "eso_workload_identity" {
  service_account_id = google_service_account.eso.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[external-secrets/external-secrets]"
}

resource "google_project_iam_member" "eso_secret_accessor" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.eso.email}"
}
