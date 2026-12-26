# -----------------------------------------------------------------------------
# L2 Data — Workload Identity Service Accounts (Batch Writer & API Reader)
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
