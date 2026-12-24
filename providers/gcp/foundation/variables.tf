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

variable "subnet_cidr" {
  description = "Private GKE subnet CIDR block."
  type        = string
  default     = "10.60.0.0/20"
}

variable "master_ipv4_cidr_block" {
  description = "Private /28 CIDR for the GKE control plane."
  type        = string
  default     = "172.16.0.0/28"
}

variable "gke_node_machine_type" {
  description = "GCE machine type for the private GKE Shielded workload node pool."
  type        = string
  default     = "e2-standard-4"
}

variable "argocd_chart_version" {
  description = "Pinned argo-cd Helm chart version for Per-Customer In-Cluster GitOps."
  type        = string
  default     = "7.7.16"
}

variable "bootstrap_argocd" {
  description = "Whether to bootstrap In-Cluster pull-only Argo CD after GKE creation."
  type        = bool
  default     = false
}

variable "labels" {
  description = "Additional customer-mandated GCP labels."
  type        = map(string)
  default     = {}
}
