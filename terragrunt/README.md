# Terragrunt Multi-Environment & T-Shirt Profile Orchestration

Terragrunt orchestrates `providers/{aws,azure,gcp,oci,onprem}` using **OpenTofu (`tofu`)** without duplicating `.tf` code across `dev`, `qa`, `uat`, `prod`, or across T1–T4 utility tiers.

## Key Guarantees

- **Zero Blueprint Duplication:** One OpenTofu provider module parameterized by `profiles/t{1,2,3,4}-*.hcl`.
- **Isolated State Per Utility & Environment:** Remote state paths are automatically keyed by `<utility_id>/<env>/<stack>/terraform.tfstate` inside the utility's own account/bucket (zero cross-utility state sharing).
- **Air-Gap Compatible:** Supports OpenTofu filesystem provider mirrors via `TF_CLI_CONFIG_FILE` with zero internet downloads during apply.
- **FinOps Tag Enforcement:** Injects mandatory `integrena:utility-id`, `integrena:env`, `integrena:tier`, and `integrena:managed-by` tags on all cloud resources.
