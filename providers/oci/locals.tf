locals {
  name_prefix = "integrena-${var.utility_id}-${var.env}"
  dns_label   = substr(replace("ig${var.utility_id}${var.env}", "-", ""), 0, 15)

  common_tags = merge(
    {
      integrena_utility_id = var.utility_id
      integrena_env        = var.env
      managed_by           = "opentofu"
    },
    var.freeform_tags
  )

  # Canonical topic contract: integrena/solutions/energy/.../contracts/queues.py (UtilityTopic)
  # and pubsub.topics.dlq_topic_for. Note: OCI Streaming caps retention_in_hours at 168 (7 days).
  streaming_topics = {
    "energy.outages.realtime" = {
      partitions         = 16
      retention_in_hours = 168
    }
    "energy.outages.realtime.dlq" = {
      partitions         = 8
      retention_in_hours = 168
    }
    "energy.commands.inbound" = {
      partitions         = 8
      retention_in_hours = 168
    }
    "energy.commands.inbound.dlq" = {
      partitions         = 4
      retention_in_hours = 168
    }
    "energy.hes.command_responses" = {
      partitions         = 8
      retention_in_hours = 168
    }
    "energy.hes.command_responses.dlq" = {
      partitions         = 4
      retention_in_hours = 168
    }
  }
}

data "oci_objectstorage_namespace" "cell" {
  compartment_id = var.compartment_id
}

data "oci_core_services" "all_oci_services" {
  filter {
    name   = "name"
    values = ["All .* Services In Oracle Services Network"]
    regex  = true
  }
}
