terraform {
  required_version = ">= 1.8.0"

  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 6.18.0, < 10.0.1"
    }
    helm = {
      source  = "hashicorp/helm"
      version = ">= 2.16.0, < 3.3.1"
    }
  }
}
