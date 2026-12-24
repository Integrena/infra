# -----------------------------------------------------------------------------
# L2 Stateful Data — RDS PostgreSQL 16 Multi-AZ & Amazon MSK Kafka Cluster
# -----------------------------------------------------------------------------
resource "aws_db_subnet_group" "cell" {
  name       = "${local.name_prefix}-db-subnets"
  subnet_ids = var.private_data_subnet_ids
  tags       = local.common_tags
}

resource "aws_security_group" "postgres" {
  name        = "${local.name_prefix}-postgres-sg"
  description = "Allow PostgreSQL 5432 strictly from EKS worker subnets"
  vpc_id      = var.vpc_id

  ingress {
    description     = "PostgreSQL from EKS cluster security groups"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = var.eks_cluster_security_group_ids
  }

  tags = local.common_tags
}

resource "aws_db_instance" "postgres" {
  identifier                          = "${local.name_prefix}-pg16"
  engine                              = "postgres"
  engine_version                      = "16.6"
  instance_class                      = var.postgres_instance_class
  allocated_storage                   = 100
  max_allocated_storage               = 1000
  storage_type                        = "gp3"
  storage_encrypted                   = true
  kms_key_id                          = var.kms_key_arn
  db_name                             = "integrena"
  username                            = "integrena_admin"
  manage_master_user_password         = true
  master_user_secret_kms_key_id       = var.kms_key_arn
  multi_az                            = true
  publicly_accessible                 = false
  db_subnet_group_name                = aws_db_subnet_group.cell.name
  vpc_security_group_ids              = [aws_security_group.postgres.id]
  backup_retention_period             = 35
  deletion_protection                 = true
  skip_final_snapshot                 = false
  final_snapshot_identifier           = "${local.name_prefix}-final-snapshot"
  copy_tags_to_snapshot               = true
  iam_database_authentication_enabled = true
  performance_insights_enabled        = true
  performance_insights_kms_key_id     = var.kms_key_arn
  auto_minor_version_upgrade          = true
  enabled_cloudwatch_logs_exports     = ["postgresql", "upgrade"]
  tags                                = local.common_tags
}

resource "aws_security_group" "msk" {
  name        = "${local.name_prefix}-msk-sg"
  description = "Allow Kafka IAM SASL TLS 9098 strictly from EKS private cluster SGs"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Kafka IAM SASL TLS from EKS"
    from_port       = 9098
    to_port         = 9098
    protocol        = "tcp"
    security_groups = var.eks_cluster_security_group_ids
  }

  tags = local.common_tags
}

resource "aws_cloudwatch_log_group" "msk" {
  name              = "/integrena/${local.name_prefix}/msk"
  retention_in_days = 90
  kms_key_id        = var.kms_key_arn
  tags              = local.common_tags
}

resource "aws_msk_cluster" "storm_bus" {
  cluster_name           = "${local.name_prefix}-kafka"
  kafka_version          = "3.7.x"
  number_of_broker_nodes = length(var.private_data_subnet_ids)

  broker_node_group_info {
    instance_type   = "kafka.m7g.large"
    client_subnets  = var.private_data_subnet_ids
    security_groups = [aws_security_group.msk.id]
    storage_info {
      ebs_storage_info {
        volume_size = 200
      }
    }
  }

  encryption_info {
    encryption_at_rest_kms_key_arn = var.kms_key_arn
    encryption_in_transit {
      client_broker = "TLS"
      in_cluster    = true
    }
  }

  client_authentication {
    unauthenticated = false
    sasl {
      iam = true
    }
  }

  logging_info {
    broker_logs {
      cloudwatch_logs {
        enabled   = true
        log_group = aws_cloudwatch_log_group.msk.name
      }
    }
  }

  tags = local.common_tags
}
