# -----------------------------------------------------------------------------
# OCI Vault, HSM-Backed AES-256 CMEK & Compartment-Scoped Service-Principal Policies
# -----------------------------------------------------------------------------
resource "oci_kms_vault" "cell" {
  compartment_id = var.compartment_id
  display_name   = "${local.name_prefix}-vault"
  vault_type     = "DEFAULT"
  freeform_tags  = local.common_tags

  lifecycle {
    prevent_destroy = true
  }
}

resource "oci_kms_key" "cell" {
  compartment_id      = var.compartment_id
  display_name        = "${local.name_prefix}-cmek"
  management_endpoint = oci_kms_vault.cell.management_endpoint
  protection_mode     = "HSM"

  key_shape {
    algorithm = "AES"
    length    = 32
  }

  freeform_tags = local.common_tags

  lifecycle {
    prevent_destroy = true
  }
}

# Required for Object Storage, OKE, Streaming, and PostgreSQL to encrypt/decrypt with CMEK.
resource "oci_identity_policy" "cell_service_kms" {
  compartment_id = var.compartment_id
  name           = "${local.name_prefix}-service-kms"
  description    = "Least-privilege KMS key usage grants for ${local.name_prefix} OCI services."

  statements = [
    "Allow service objectstorage-${var.region} to use keys in compartment id ${var.compartment_id} where target.key.id = '${oci_kms_key.cell.id}'",
    "Allow service oke to use keys in compartment id ${var.compartment_id} where target.key.id = '${oci_kms_key.cell.id}'",
    "Allow service streaming to use keys in compartment id ${var.compartment_id} where target.key.id = '${oci_kms_key.cell.id}'",
    "Allow service psql to read secret-bundles in compartment id ${var.compartment_id} where target.secret.id = '${var.psql_admin_password_secret_id}'",
  ]

  freeform_tags = local.common_tags
}
