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
