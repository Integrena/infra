output "cell_endpoints" {
  description = "Standardized cloud-agnostic endpoint contract consumed by charts/integrena-cell."
  value = {
    cluster_name            = var.cluster_name
    postgres_host           = google_sql_database_instance.postgres.private_ip_address
    postgres_port           = 5432
    kafka_bootstrap_servers = var.kafka_bootstrap_servers
    object_store_scheme     = "gcs"
    object_store_endpoint   = "https://storage.googleapis.com"
    object_store_bucket     = google_storage_bucket.data.name
    object_store_allow_http = false
  }
}

output "data_security_outputs" {
  description = "Least-privilege GCP Workload Identity Service Accounts bound to the Medallion GCS bucket."
  value = {
    batch_worker = google_service_account.batch_worker.email
    api_readonly = google_service_account.api_readonly.email
  }
}
