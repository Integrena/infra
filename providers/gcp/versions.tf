terraform {
  required_version = ">= 1.8.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.14.0, < 8.12.1"
    }
    helm = {
      source  = "hashicorp/helm"
      version = ">= 2.16.0, < 3.3.1"
    }
  }
}
