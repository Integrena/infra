output "foundation_context" {
  description = "L1 Foundation outputs consumed declaratively by L2 providers/oci/data via Terragrunt dependency."
  value = {
    cell_id                = var.cell_id
    tenancy_mode           = var.tenancy_mode
    vcn_id                 = oci_core_vcn.cell.id
    private_data_subnet_id = oci_core_subnet.private_data.id
    postgres_nsg_id        = oci_core_network_security_group.postgres.id
    streaming_nsg_id       = oci_core_network_security_group.streaming.id
    kms_key_id             = oci_kms_key.cell.id
    cluster_name           = oci_containerengine_cluster.cell.name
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
    secret_store_ref = "cell-secret-store"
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
