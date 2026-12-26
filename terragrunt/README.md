# Terragrunt Multi-Environment & T-Shirt Profile Orchestration

Terragrunt orchestrates **World 1 Cloud Vendor IaC** (`providers/{aws,azure,gcp,oci}`) using **OpenTofu (`tofu`)** without duplicating `.tf` code across `dev`, `qa`, `uat`, `prod`, or across T1–T4 sizing tiers.

> **Private Data Center / Air-Gapped / BYO-K8s:** Skip Terragrunt & OpenTofu completely — deploy directly via **Flux CD v2** ([gitops/flux/](../gitops/flux/README.md)) with `gitops/flux/data-services/` enabled.

## Reference Examples

- [examples/aws-managed/](examples/aws-managed/foundation/terragrunt.hcl) — **Managed Cloud Mode:** `providers/aws/foundation` + `providers/aws/data` (EKS + RDS + MSK + S3).
- [examples/aws-pure-k8s/](examples/aws-pure-k8s/foundation/terragrunt.hcl) — **Cloud Pure-K8s Mode:** `providers/aws/foundation` ONLY (EKS + Flux bootstrap; Flux reconciles `gitops/flux/data-services/` in-cluster with zero RDS/MSK lock-in).

## Key Guarantees

- **Zero Blueprint Duplication:** One OpenTofu cloud module parameterized by `profiles/t{1,2,3,4}-*.hcl`.
- **Isolated State Per Cell & Environment:** Remote state paths are automatically keyed by `<cell_id>/<env>/<stack>/terraform.tfstate` inside the customer's own cloud account/bucket (zero cross-cell state sharing).
- **Air-Gap Compatible:** Supports OpenTofu filesystem provider mirrors via `TF_CLI_CONFIG_FILE` with zero internet downloads during apply.
- **FinOps Tag Enforcement:** Injects harmonized cloud-native tags (`integrena.io/{cell-id,tenancy-mode,env,tier,layer,managed-by}` on AWS; `integrena_{cell_id,tenancy_mode,env,tier,layer,managed_by}` on Azure, GCP, and OCI) with zero duplicate tag keys.
