variable "compartment_id" {
  description = "Customer OCI Compartment OCID hosting the isolated Utility Cell."
  type        = string
  validation {
    condition     = startswith(var.compartment_id, "ocid1.compartment.") || startswith(var.compartment_id, "ocid1.tenancy.")
    error_message = "compartment_id must be a valid OCI compartment or tenancy OCID."
  }
}

variable "tenancy_ocid" {
  description = "Customer OCI Tenancy OCID (used for service principals and IAM policy scoping)."
  type        = string
  validation {
    condition     = startswith(var.tenancy_ocid, "ocid1.tenancy.")
    error_message = "tenancy_ocid must start with 'ocid1.tenancy.'."
  }
}

variable "region" {
  description = "Target OCI region identifier (e.g., us-ashburn-1, ap-mumbai-1)."
  type        = string
}

variable "availability_domain" {
  description = "Target OCI Availability Domain name for the OKE workload node pool."
  type        = string
}

variable "utility_id" {
  description = "RFC-1123 single-tenant utility identifier."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,30}[a-z0-9])?$", var.utility_id))
    error_message = "utility_id must be lowercase alphanumeric with hyphens (<= 32 chars)."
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

variable "vcn_cidr" {
  description = "Dedicated VCN IPv4 CIDR block for the Utility Cell."
  type        = string
  default     = "10.70.0.0/16"
}

variable "oke_endpoint_subnet_cidr" {
  description = "Private /28 subnet CIDR for the OKE Kubernetes API server endpoint."
  type        = string
  default     = "10.70.0.0/28"
}

variable "private_app_subnet_cidr" {
  description = "Private subnet CIDR for OKE worker nodes."
  type        = string
  default     = "10.70.10.0/24"
}

variable "private_pods_subnet_cidr" {
  description = "Dedicated private subnet CIDR for OKE VCN-Native Pod VNICs."
  type        = string
  default     = "10.70.128.0/18"
}

variable "private_data_subnet_cidr" {
  description = "Private subnet CIDR for OCI PostgreSQL 16 and Streaming private endpoints (no NAT egress)."
  type        = string
  default     = "10.70.20.0/24"
}

variable "pods_cidr" {
  description = "Kubernetes pod CIDR block for OKE cluster network metadata."
  type        = string
  default     = "10.244.0.0/16"
}

variable "services_cidr" {
  description = "Kubernetes service CIDR block."
  type        = string
  default     = "10.96.0.0/16"
}

variable "oke_kubernetes_version" {
  description = "Pinned OKE Kubernetes version."
  type        = string
  default     = "v1.31.1"
}

variable "oke_node_shape" {
  description = "OCI flexible compute shape for the OKE workload node pool."
  type        = string
  default     = "VM.Standard.E4.Flex"
}

variable "oke_node_ocpus" {
  description = "OCPUs per OKE worker node."
  type        = number
  default     = 2
  validation {
    condition     = var.oke_node_ocpus >= 1
    error_message = "oke_node_ocpus must be >= 1."
  }
}

variable "oke_node_memory_gbs" {
  description = "Memory (GB) per OKE worker node."
  type        = number
  default     = 32
  validation {
    condition     = var.oke_node_memory_gbs >= 16
    error_message = "oke_node_memory_gbs must be >= 16."
  }
}

variable "oke_node_count" {
  description = "Initial node count in the OKE workload node pool."
  type        = number
  default     = 2
  validation {
    condition     = var.oke_node_count >= 1
    error_message = "oke_node_count must be >= 1."
  }
}

variable "oke_node_image_id" {
  description = "OKE-compatible Oracle Linux image OCID for worker nodes."
  type        = string
  validation {
    condition     = startswith(var.oke_node_image_id, "ocid1.image.")
    error_message = "oke_node_image_id must start with 'ocid1.image.'."
  }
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

variable "argocd_chart_version" {
  description = "Pinned argo-cd Helm chart version for Per-Customer In-Cluster GitOps."
  type        = string
  default     = "7.7.16"
}

variable "bootstrap_argocd" {
  description = "Whether to bootstrap In-Cluster pull-only Argo CD after OKE creation."
  type        = bool
  default     = false
}

variable "freeform_tags" {
  description = "Additional customer-mandated OCI freeform tags."
  type        = map(string)
  default     = {}
}
