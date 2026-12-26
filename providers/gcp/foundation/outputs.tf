output "foundation_context" {
  description = "L1 Foundation outputs consumed declaratively by L2 providers/gcp/data via Terragrunt dependency."
  value = {
    cell_id           = var.cell_id
    tenancy_mode      = var.tenancy_mode
    vpc_network_id    = google_compute_network.cell.id
    psa_peering_name  = google_service_networking_connection.private_vpc_connection.peering
    kms_crypto_key_id = google_kms_crypto_key.cell.id
    cluster_name      = google_container_cluster.cell.name
  }
}

output "secret_store_config" {
  description = "External Secrets Operator (ESO) backend metadata for GCP Secret Manager."
  value = {
    provider         = "gcp"
    project_id       = var.project_id
    kms_key_id       = google_kms_crypto_key.cell.id
    eso_sa_email     = google_service_account.eso.email
    secret_store_ref = "cell-secret-store"
  }
}

output "gitops_bootstrap_info" {
  description = "Per-Customer In-Cluster Flux CD v2 deployment status."
  value = {
    engine        = "flux"
    bootstrapped  = var.bootstrap_flux
    namespace     = "flux-system"
    chart_version = var.flux_chart_version
  }
}
