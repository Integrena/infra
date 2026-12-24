variable "cell_id" {
  description = "RFC-1123 cell identifier (e.g., acme-power or shared-na-cell-01)."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,40}[a-z0-9])?$", var.cell_id))
    error_message = "cell_id must be lowercase alphanumeric with hyphens (<= 42 chars)."
  }
}

variable "env" {
  description = "Deployment environment (dev, qa, uat, prod)."
  type        = string
  validation {
    condition     = contains(["dev", "qa", "uat", "prod"], var.env)
    error_message = "env must be one of dev, qa, uat, prod."
  }
}

variable "tenancy_mode" {
  description = "Cell isolation mode matching RuntimeSettings TenancyMode: dedicated or multi_tenant."
  type        = string
  default     = "dedicated"
  validation {
    condition     = contains(["dedicated", "multi_tenant"], var.tenancy_mode)
    error_message = "tenancy_mode must be dedicated or multi_tenant."
  }
}

variable "aws_region" {
  description = "Target AWS region inside the customer's AWS account."
  type        = string
}

variable "vpc_id" {
  description = "Private VPC ID from L1 providers/aws/foundation."
  type        = string
}

variable "private_data_subnet_ids" {
  description = "Private data subnet IDs from L1 providers/aws/foundation (minimum 2 AZs)."
  type        = list(string)
  validation {
    condition     = length(var.private_data_subnet_ids) >= 2
    error_message = "At least two private data subnets are required for HA RDS and MSK."
  }
}

variable "kms_key_arn" {
  description = "Customer-managed KMS key ARN from L1 providers/aws/foundation."
  type        = string
}

variable "cluster_name" {
  description = "EKS cluster name from L1 providers/aws/foundation."
  type        = string
}

variable "eks_cluster_security_group_ids" {
  description = "EKS cluster security group IDs allowed to reach PostgreSQL 5432 and MSK 9098."
  type        = list(string)
}

variable "oidc_provider_arn" {
  description = "EKS OIDC provider ARN from L1 providers/aws/foundation for IRSA data roles."
  type        = string
}

variable "oidc_provider_host" {
  description = "EKS OIDC issuer host (without https://) from L1 providers/aws/foundation."
  type        = string
}

variable "cell_namespace" {
  description = "Kubernetes namespace hosting the Integrena Utility Cell workloads (for IRSA trust)."
  type        = string
  default     = "integrena-cell"
}

variable "cell_release_name" {
  description = "Helm release name for the Integrena Utility Cell (for IRSA ServiceAccount binding)."
  type        = string
  default     = "integrena"
}

variable "postgres_instance_class" {
  description = "RDS PostgreSQL 16 Multi-AZ instance class."
  type        = string
  default     = "db.r6g.large"
}

variable "worm_retention_days" {
  description = "S3 Object Lock WORM retention period in days for Bronze/Audit compliance."
  type        = number
  default     = 2555 # 7 years regulatory retention
  validation {
    condition     = var.worm_retention_days >= 30
    error_message = "worm_retention_days must be at least 30 days."
  }
}

variable "tags" {
  description = "Additional customer-mandated resource tags."
  type        = map(string)
  default     = {}
}
