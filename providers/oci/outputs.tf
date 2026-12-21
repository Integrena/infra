output "cell_endpoints" {
  description = "Standardized cloud-agnostic endpoint contract consumed by charts/integrena-cell."
  value = {
    cluster_name            = oci_containerengine_cluster.cell.name
    postgres_host           = data.oci_psql_db_system_connection_detail.postgres.primary_db_endpoint[0].fqdn
    postgres_port           = 5432
    kafka_bootstrap_servers = oci_streaming_stream_pool.storm_bus.kafka_settings[0].bootstrap_servers
    object_store_scheme     = "s3"
    object_store_endpoint   = "https://${data.oci_objectstorage_namespace.cell.namespace}.compat.objectstorage.${var.region}.oraclecloud.com"
    object_store_bucket     = oci_objectstorage_bucket.data.name
    object_store_allow_http = false
  }
}

output "secret_store_config" {
  description = "External Secrets Operator (ESO) backend metadata for OCI Vault."
  value = {
    provider         = "oracle"
    vault_id         = oci_kms_vault.cell.id
    kms_key_id       = oci_kms_key.cell.id
    region           = var.region
    compartment_id   = var.compartment_id
    tenancy_ocid     = var.tenancy_ocid
    secret_store_ref = "utility-secret-store"
  }
}

output "argocd_bootstrap_info" {
  description = "Per-Customer In-Cluster Argo CD deployment status."
  value = {
    bootstrapped  = var.bootstrap_argocd
    namespace     = "argocd"
    chart_version = var.argocd_chart_version
  }
}
