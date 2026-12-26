# OpenTofu Cloud Vendor Modules (`providers/`)

`providers/` is **World 1 — Cloud Vendor IaC ONLY** (`aws`, `azure`, `gcp`, `oci`). Every cloud provider is split uniformly into **two isolated OpenTofu layers** orchestrated via `terragrunt/` so cluster substrate (`L1`) and optional managed PaaS data engines (`L2`) maintain separate state files, blast radii, and approval gates.

> **Pure Kubernetes & Private Data Center Rule (Zero Duplication):**
> OpenTofu **never** installs in-cluster Kubernetes stateful operators (OpenBao, CloudNativePG, Strimzi Kafka, MinIO WORM). All Pure-Kubernetes stateful data services live **once** in [gitops/flux/data-services/](../gitops/flux/data-services/operators/kustomization.yaml) and are reconciled by **Flux CD v2** identically across AWS/GCP/Azure/OCI Pure-K8s and Private Data Center Air-Gap clusters (requiring **zero Terraform** for Private DC / BYO-K8s).

## All 9 Deployment Modes + Hybrid & SaaS

| Deployment Mode | World 1: OpenTofu (`providers/`) | World 2: Flux CD (`gitops/flux/`) |
| :--- | :--- | :--- |
| **AWS / GCP / Azure / OCI Managed** | `providers/<cloud>/foundation` + `providers/<cloud>/data` | `infrastructure/` + `observability/` + `apps/` (`data-services/` OFF) |
| **AWS / GCP / Azure / OCI Pure K8s** | `providers/<cloud>/foundation` ONLY *(or none if BYO-K8s)* | `infrastructure/` + **`data-services/` ON** + `observability/` + `apps/` |
| **Private Data Center Pure K8s** | **None (Zero Terraform!)** | `infrastructure/` + **`data-services/` ON** + `observability/` + `apps/` |
| **Hybrid (e.g., Cloud RDS/S3 + In-Cluster Kafka)** | `providers/<cloud>/foundation` + selected `data` | `infrastructure/` + **individual `data-services/` switch** + `observability/` + `apps/` |

## Uniform 2-Layer Contract Across All 4 Cloud Providers

All 8 cloud modules (`providers/{aws,azure,gcp,oci}/{foundation,data}/`) accept neutral `cell_id` and `tenancy_mode` (`"dedicated"` | `"multi_tenant"`) inputs:

- **`providers/<cloud>/foundation/` (L1 — Cloud Network, KMS, Private K8s & Flux Bootstrap):**
  - Exports: `foundation_context`, `secret_store_config` (`secret_store_ref = "cell-secret-store"`), `gitops_bootstrap_info` (`engine = "flux"`).
- **`providers/<cloud>/data/` (L2 — Optional Cloud-Managed PaaS Data Core):**
  - Consumes L1 `foundation_context` via Terragrunt `dependency "foundation"` and provisions managed PostgreSQL 16 HA (PITR), Kafka / Event Hubs / OCI Streaming, WORM Object Storage, and workload IAM roles.
  - Exports: `cell_endpoints` (`cluster_name`, `postgres_host`, `postgres_port`, `kafka_bootstrap_servers`, `object_store_scheme`, `object_store_endpoint`, `object_store_bucket`, `object_store_allow_http`) and `data_security_outputs`.
- **`providers/<cloud>/manifests/` (Cloud Substrate CRs):**
  - Cloud-specific cluster CRs strictly outside `charts/` (e.g., `providers/aws/manifests/karpenter-nodepool.yaml`).

## Reference Terragrunt Examples
- **Cloud Managed (AWS EKS + RDS/MSK/S3):** [terragrunt/examples/aws-managed/](../terragrunt/examples/aws-managed/foundation/terragrunt.hcl)
- **Cloud Pure-K8s (AWS EKS + Flux `data-services/`):** [terragrunt/examples/aws-pure-k8s/](../terragrunt/examples/aws-pure-k8s/foundation/terragrunt.hcl)
