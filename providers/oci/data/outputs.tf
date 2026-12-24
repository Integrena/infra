output "cell_endpoints" {
  description = "Standardized cloud-agnostic endpoint contract consumed by charts/integrena-cell."
  value = {
    cluster_name            = var.cluster_name
    postgres_host           = data.oci_psql_db_system_connection_detail.postgres.primary_db_endpoint[0].fqdn
    postgres_port           = 5432
    kafka_bootstrap_servers = oci_streaming_stream_pool.storm_bus.kafka_settings[0].bootstrap_servers
    object_store_scheme     = "s3"
    object_store_endpoint   = "https://${data.oci_objectstorage_namespace.cell.namespace}.compat.objectstorage.${var.region}.oraclecloud.com"
    object_store_bucket     = oci_objectstorage_bucket.data.name
    object_store_allow_http = false
  }
}

output "data_security_outputs" {
  description = "L2 data-layer OCI PostgreSQL and Streaming identifiers."
  value = {
    postgres_db_system_id = oci_psql_db_system.postgres.id
    stream_pool_id        = oci_streaming_stream_pool.storm_bus.id
  }
}
