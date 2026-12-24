# -----------------------------------------------------------------------------
# L2 Stateful Data — OCI Object Storage Medallion Bucket (WORM, CMEK, Private)
# -----------------------------------------------------------------------------
resource "oci_objectstorage_bucket" "data" {
  compartment_id        = var.compartment_id
  namespace             = data.oci_objectstorage_namespace.cell.namespace
  name                  = "${local.name_prefix}-data"
  access_type           = "NoPublicAccess"
  versioning            = "Enabled"
  object_events_enabled = true
  kms_key_id            = var.kms_key_id

  retention_rules {
    display_name = "medallion-worm-retention"
    duration {
      time_amount = tostring(var.worm_retention_days)
      time_unit   = "DAYS"
    }
    time_rule_locked = var.worm_rule_lock_at_utc
  }

  freeform_tags = local.common_tags
}
