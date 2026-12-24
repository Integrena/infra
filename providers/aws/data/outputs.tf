output "cell_endpoints" {
  description = "Standardized cloud-agnostic endpoint contract consumed by charts/integrena-cell."
  value = {
    cluster_name            = var.cluster_name
    postgres_host           = aws_db_instance.postgres.address
    postgres_port           = aws_db_instance.postgres.port
    kafka_bootstrap_servers = aws_msk_cluster.storm_bus.bootstrap_brokers_sasl_iam
    object_store_scheme     = "s3"
    object_store_endpoint   = "https://s3.${var.aws_region}.amazonaws.com"
    object_store_bucket     = aws_s3_bucket.data.bucket
    object_store_allow_http = false
  }
}

output "data_security_outputs" {
  description = "L2 data-layer secret ARN and least-privilege IRSA roles bound to the Medallion S3 bucket."
  value = {
    db_secret_arn = try(aws_db_instance.postgres.master_user_secret[0].secret_arn, "")
    batch_worker  = aws_iam_role.batch_worker.arn
    api_readonly  = aws_iam_role.api_readonly.arn
  }
}
