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

variable "location" {
  description = "Target Azure region inside the customer's subscription."
  type        = string
}

variable "vnet_cidr" {
  description = "Private VNet address space for the isolated Utility Cell."
  type        = string
  default     = "10.50.0.0/16"
}

variable "kubernetes_version" {
  description = "Azure AKS Kubernetes version."
  type        = string
  default     = "1.31"
}

variable "flux_chart_version" {
  description = "Pinned flux2 Helm chart version for Per-Customer In-Cluster GitOps."
  type        = string
  default     = "2.15.0"
}

variable "bootstrap_flux" {
  description = "Whether to bootstrap In-Cluster pull-only Flux CD v2 after AKS creation."
  type        = bool
  default     = false
}

variable "tags" {
  description = "Additional customer-mandated Azure tags."
  type        = map(string)
  default     = {}
}
