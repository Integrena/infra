variable "compartment_id" {
  description = "Customer OCI Compartment OCID hosting the isolated Utility Cell."
  type        = string
  validation {
    condition     = startswith(var.compartment_id, "ocid1.compartment.") || startswith(var.compartment_id, "ocid1.tenancy.")
    error_message = "compartment_id must be a valid OCI compartment or tenancy OCID."
  }
}

variable "region" {
  description = "Target OCI region identifier (e.g., us-ashburn-1, ap-mumbai-1)."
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

variable "private_data_subnet_id" {
  description = "Private data subnet OCID from L1 providers/oci/foundation."
  type        = string
}

variable "postgres_nsg_id" {
  description = "PostgreSQL NSG OCID from L1 providers/oci/foundation."
  type        = string
}

variable "streaming_nsg_id" {
  description = "OCI Streaming NSG OCID from L1 providers/oci/foundation."
  type        = string
}

variable "kms_key_id" {
  description = "HSM-backed CMEK OCID from L1 providers/oci/foundation."
  type        = string
}

variable "cluster_name" {
  description = "OKE cluster name from L1 providers/oci/foundation."
  type        = string
}

variable "psql_shape" {
  description = "OCI Database with PostgreSQL compute shape."
  type        = string
  default     = "PostgreSQL.VM.Standard.E4.Flex"
}

variable "psql_instance_count" {
  description = "PostgreSQL node count (2+ for HA primary + standby)."
  type        = number
  default     = 2
  validation {
    condition     = var.psql_instance_count >= 1
    error_message = "psql_instance_count must be >= 1."
  }
}

variable "psql_ocpu_count" {
  description = "OCPUs per PostgreSQL instance."
  type        = number
  default     = 2
  validation {
    condition     = var.psql_ocpu_count >= 1
    error_message = "psql_ocpu_count must be >= 1."
  }
}

variable "psql_memory_gbs" {
  description = "Memory (GB) per PostgreSQL instance."
  type        = number
  default     = 32
  validation {
    condition     = var.psql_memory_gbs >= 8
    error_message = "psql_memory_gbs must be >= 8."
  }
}

variable "psql_admin_username" {
  description = "PostgreSQL admin username."
  type        = string
  default     = "integrena_admin"
}

variable "psql_admin_password_secret_id" {
  description = "OCID of the OCI Vault secret storing the PostgreSQL admin password (zero plaintext secrets)."
  type        = string
  validation {
    condition     = startswith(var.psql_admin_password_secret_id, "ocid1.vaultsecret.")
    error_message = "psql_admin_password_secret_id must start with 'ocid1.vaultsecret.'."
  }
}

variable "psql_admin_password_secret_version" {
  description = "Secret version number in OCI Vault for the PostgreSQL admin password."
  type        = number
  default     = 1
  validation {
    condition     = var.psql_admin_password_secret_version >= 1
    error_message = "psql_admin_password_secret_version must be >= 1."
  }
}

variable "worm_retention_days" {
  description = "Object Storage WORM retention duration in days (default 7 years)."
  type        = number
  default     = 2555
  validation {
    condition     = var.worm_retention_days >= 30
    error_message = "worm_retention_days must be at least 30 days."
  }
}

variable "worm_rule_lock_at_utc" {
  description = "Optional RFC-3339 timestamp to irreversibly lock the Bronze WORM retention rule (recommended for production)."
  type        = string
  default     = null
}

variable "kafka_topics" {
  description = "Open-closed map of OCI Streaming Kafka-compatible topics (name -> partitions and retention_in_hours <= 168)."
  type = map(object({
    partitions         = number
    retention_in_hours = number
  }))
  default = {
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

variable "freeform_tags" {
  description = "Additional customer-mandated OCI freeform tags."
  type        = map(string)
  default     = {}
}
