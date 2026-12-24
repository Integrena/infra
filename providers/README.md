# OpenTofu Provider Modules (`providers/`)

Every cloud provider (`aws`, `azure`, `gcp`, `oci`) is split into **two isolated OpenTofu layers** orchestrated via `terragrunt/` so networking/cluster substrate (`L1`) and stateful data engines (`L2`) maintain separate state files, blast radii, and approval gates. All 9 provider modules accept industry- and tenancy-neutral `cell_id` and `tenancy_mode` (`"dedicated"` | `"multi_tenant"`) inputs and export `secret_store_ref = "cell-secret-store"`:

- **`providers/<cloud>/foundation/` (L1 — Infra Foundation & Cluster Substrate):**
  - Provisions private VPC/VNet, subnets, flow logs, KMS/HSM/Vault, Private K8s cluster + worker node pools, OIDC/Workload Identity ESO role, and optional in-cluster Argo CD.
  - Exports: `foundation_context`, `secret_store_config`, `argocd_bootstrap_info`.
- **`providers/<cloud>/data/` (L2 — Stateful Data Core):**
  - Consumes L1 `foundation_context` via Terragrunt `dependency "foundation"` and provisions PostgreSQL 16 HA (PITR), Kafka / Event Hubs / OCI Streaming, WORM Object Storage, and data-scoped workload IAM roles.
  - Exports: `cell_endpoints` (`cluster_name`, `postgres_host`, `postgres_port`, `kafka_bootstrap_servers`, `object_store_scheme`, `object_store_endpoint`, `object_store_bucket`, `object_store_allow_http`) and `data_security_outputs`.
- **`providers/<cloud>/manifests/` (L1 Provider-Specific K8s Manifests):**
  - Cloud/on-prem substrate CRs strictly outside `charts/integrena-cell/` (e.g., `providers/aws/manifests/karpenter-nodepool.yaml`, `providers/onprem/manifests/*`).

## Customer Onboarding Access Model (Short-Lived OIDC — Zero Static Keys)

In the Managed BYOC operating model, **Integrena operates deployments** while **the customer retains full ownership of their cloud account and data**:

1. **AWS (`providers/aws/{foundation,data,manifests}/`):** IAM OIDC Identity Provider for `https://token.actions.githubusercontent.com` scoped to `repo:Integrena/cell-<cell-id>:*`.
2. **Azure (`providers/azure/{foundation,data}/`):** User-Assigned Managed Identity with Federated Identity Credential scoped to `repo:Integrena/cell-<cell-id>:environment:prod`.
3. **GCP (`providers/gcp/{foundation,data}/`):** Workload Identity Federation scoped to `Integrena/cell-<cell-id>` bound to a dedicated Terraform Service Account.
4. **OCI (`providers/oci/{foundation,data}/`):** Compartment-scoped OCI IAM Dynamic Group / Policy with PostgreSQL credentials in OCI Vault (`psql_admin_password_secret_id`, zero plaintext secrets). *Note: OCI Streaming caps retention at 7 days (`168h`); utilities requiring 30-day DLQ retention on OCI may deploy Strimzi via `providers/onprem/manifests/kafka-cluster.yaml`.*
5. **On-Premises / Air-Gapped (`providers/onprem/` + `providers/onprem/manifests/`):** Customer applies `providers/onprem/` for operator bootstrap and `providers/onprem/manifests/` (`postgres-cluster.yaml`, `kafka-cluster.yaml`, `minio-tenant.yaml`, `cluster-secret-store.yaml`) for L2 stateful CRs.

## Example 2-Layer Terragrunt Layout

See [terragrunt/examples/aws-cell/foundation/terragrunt.hcl](../terragrunt/examples/aws-cell/foundation/terragrunt.hcl) and [terragrunt/examples/aws-cell/data/terragrunt.hcl](../terragrunt/examples/aws-cell/data/terragrunt.hcl) for the canonical L1 → L2 `dependency "foundation"` pattern with isolated state files.
