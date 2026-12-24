variable "cell_id" {
  description = "RFC-1123 cell identifier (e.g., acme-power or shared-na-cell-01)."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,24}[a-z0-9])?$", var.cell_id))
    error_message = "cell_id must be lowercase alphanumeric with hyphens (<= 26 chars)."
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

variable "kafka_topics" {
  description = "Open-closed map of Event Hubs Kafka topics (name -> partition_count and message_retention days)."
  type = map(object({
    partition_count   = number
    message_retention = number
  }))
  default = {
    "energy.outages.realtime" = {
      partition_count   = 16
      message_retention = 7
    }
    "energy.outages.realtime.dlq" = {
      partition_count   = 8
      message_retention = 30
    }
    "energy.commands.inbound" = {
      partition_count   = 8
      message_retention = 7
    }
    "energy.commands.inbound.dlq" = {
      partition_count   = 4
      message_retention = 30
    }
    "energy.hes.command_responses" = {
      partition_count   = 8
      message_retention = 7
    }
    "energy.hes.command_responses.dlq" = {
      partition_count   = 4
      message_retention = 30
    }
  }
}

variable "tags" {
  description = "Additional customer-mandated Azure tags."
  type        = map(string)
  default     = {}
}
