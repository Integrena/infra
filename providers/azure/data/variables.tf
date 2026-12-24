variable "utility_id" {
  description = "RFC-1123 single-tenant utility identifier (e.g., acme-power)."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,24}[a-z0-9])?$", var.utility_id))
    error_message = "utility_id must be lowercase alphanumeric with hyphens (<= 26 chars)."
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

variable "resource_group_name" {
  description = "Resource group name from L1 providers/azure/foundation."
  type        = string
}

variable "location" {
  description = "Target Azure region inside the customer's subscription."
  type        = string
}

variable "virtual_network_id" {
  description = "Private VNet ID from L1 providers/azure/foundation."
  type        = string
}

variable "private_endpoints_subnet_id" {
  description = "Private endpoints subnet ID from L1 providers/azure/foundation."
  type        = string
}

variable "postgres_subnet_id" {
  description = "Delegated PostgreSQL subnet ID from L1 providers/azure/foundation."
  type        = string
}

variable "cluster_name" {
  description = "AKS cluster name from L1 providers/azure/foundation."
  type        = string
}

variable "postgres_sku_name" {
  description = "Azure Database for PostgreSQL Flexible Server 16 SKU."
  type        = string
  default     = "GP_Standard_D4ds_v5"
}

variable "postgres_admin_password" {
  description = "Initial PostgreSQL administrator password (supplied via ephemeral CI secret or Key Vault)."
  type        = string
  sensitive   = true
}

variable "worm_retention_days" {
  description = "Immutable blob WORM retention period in days."
  type        = number
  default     = 2555
  validation {
    condition     = var.worm_retention_days >= 30
    error_message = "worm_retention_days must be at least 30 days."
  }
}

variable "tags" {
  description = "Additional customer-mandated Azure tags."
  type        = map(string)
  default     = {}
}
