# Terragrunt Multi-Environment & T-Shirt Profile Orchestration

Terragrunt orchestrates `providers/{aws,azure,gcp,oci,onprem}` using **OpenTofu (`tofu`)** without duplicating `.tf` code across `dev`, `qa`, `uat`, `prod`, or across T1–T4 utility tiers.

## Key Guarantees

- **Zero Blueprint Duplication:** One OpenTofu provider module parameterized by `profiles/t{1,2,3,4}-*.hcl`.
- **Isolated State Per Cell & Environment:** Remote state paths are automatically keyed by `<cell_id>/<env>/<stack>/terraform.tfstate` inside the cell's own account/bucket (zero cross-cell state sharing).
- **Air-Gap Compatible:** Supports OpenTofu filesystem provider mirrors via `TF_CLI_CONFIG_FILE` with zero internet downloads during apply.
- **FinOps Tag Enforcement:** Injects harmonized cloud-native tags (`integrena.io/{cell-id,tenancy-mode,env,tier,layer,managed-by}` on AWS; `integrena_{cell_id,tenancy_mode,env,tier,layer,managed_by}` on Azure, GCP, and OCI) with zero duplicate tag keys.
