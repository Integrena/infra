terraform {
  required_version = ">= 1.8.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 4.14.0, < 5.16.1"
    }
    helm = {
      source  = "hashicorp/helm"
      version = ">= 2.16.0, < 3.3.1"
    }
  }
}
