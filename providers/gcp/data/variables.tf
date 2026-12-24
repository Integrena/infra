variable "project_id" {
  description = "Customer GCP Project ID hosting the isolated Utility Cell."
  type        = string
}

variable "cell_id" {
  description = "RFC-1123 cell identifier (e.g., acme-power or shared-na-cell-01)."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,30}[a-z0-9])?$", var.cell_id))
    error_message = "cell_id must be lowercase alphanumeric with hyphens (<= 32 chars)."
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

variable "region" {
  description = "Target GCP region inside the customer's project."
  type        = string
}

variable "vpc_network_id" {
  description = "Private VPC network ID from L1 providers/gcp/foundation (with PSA peering ready)."
  type        = string
}

variable "kms_crypto_key_id" {
  description = "Cloud KMS CMEK crypto key ID from L1 providers/gcp/foundation."
  type        = string
}

variable "cluster_name" {
  description = "GKE cluster name from L1 providers/gcp/foundation."
  type        = string
}

variable "cell_namespace" {
  description = "Kubernetes namespace hosting the Integrena Utility Cell workloads (for Workload Identity)."
  type        = string
  default     = "integrena-cell"
}

variable "cell_release_name" {
  description = "Helm release name for the Integrena Utility Cell (for Workload Identity SA binding)."
  type        = string
  default     = "integrena"
}

variable "worm_retention_seconds" {
  description = "GCS Bucket Lock retention duration in seconds (default 7 years)."
  type        = number
  default     = 220752000
  validation {
    condition     = var.worm_retention_seconds >= 2592000
    error_message = "worm_retention_seconds must be at least 30 days (2592000s)."
  }
}

variable "kafka_bootstrap_servers" {
  description = "Customer-managed GCP Managed Service for Apache Kafka or Confluent private bootstrap endpoint."
  type        = string
  default     = "kafka.integrena-cell.svc.cluster.local:9093"
}

variable "labels" {
  description = "Additional customer-mandated GCP labels."
  type        = map(string)
  default     = {}
}
