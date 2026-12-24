# Integrena Infrastructure (`infra`)

**Cloud-Agnostic & Air-Gapped On-Premises Kubernetes Cell Infrastructure (Single-Tenant & Multi-Tenant)**

Owned and operated by Integrena Cloud & Platform Security Engineering. Strictly separated from `integrena` so customer InfoSec teams can audit infrastructure modules independently without exposing application IP. Every cell is identified by a neutral `cell_id` and `tenancy_mode` (`dedicated` single-tenant customer cell or `multi_tenant` shared tenant pool, matching `RuntimeSettings.tenancy_mode`), and supports sibling multi-app charts (`charts/<app>/`) on the same L1–L3 foundation.

## Managed BYOC Operating Model & 2-Layer Topology

```mermaid
flowchart LR
  subgraph IntegrenaOps["Integrena Engineering (GitHub Org)"]
    CoreRepo["integrena<br/>Signed OCI Images"]
    InfraRepo["infra<br/>OpenTofu + integrena-cell OCI Chart"]
    CustRepo["cell-&lt;cell-id&gt;<br/>Config-Only Values &amp; Pins"]
    GHA["GitHub Actions (OIDC)<br/>Layer 1 OpenTofu Runner"]
  end

  subgraph CustomerVPC["Customer Private Cloud / Air-Gapped Datacenter (Data Never Leaves)"]
    subgraph Layer1["Layer 1 — Stateful Cloud Infra (OpenTofu)"]
      K8s["Private EKS / AKS / GKE / On-Prem K8s"]
      PG["HA PostgreSQL 16 + PITR"]
      Kafka["TLS Kafka / Event Hubs"]
      Obj["WORM Object Lock Storage"]
      KMS["KMS / Key Vault / OpenBao"]
    end

    subgraph Layer2["Layer 2 — Stateless Utility Cell (Pull-Only GitOps)"]
      Argo["In-Cluster Argo CD<br/>(Pull-Only, Zero Inbound API Port)"]
      ESO["Wave -2: ExternalSecrets"]
      Mig["Wave -1: Alembic PreSync Job"]
      Work["Wave 1-3: API, Web, Storm/AMI/ERP Bulkheads"]
    end
  end

  GHA -- "Short-Lived OIDC AssumeRole" --> Layer1
  Argo -- "HTTPS Pull (Read-Only Deploy Key)" --> CustRepo
  Argo -- "OCI Chart Pull" --> InfraRepo
  Argo --> ESO --> Mig --> Work
  Work --> PG
  Work --> Kafka
  Work --> Obj
  ESO --> KMS
```

### Architecture Layers
1. **Layer 1 — Stateful Cloud Infrastructure (`providers/{aws,azure,gcp,onprem}/`, OpenTofu HCL):**
   - Runs via GitHub Actions assuming the customer-provided scoped IAM/cloud role (OIDC federation, zero static keys).
   - Provisions private-only VPC/VNet, K8s cluster + worker node pools (EKS/AKS/GKE/On-Prem), HA PostgreSQL 16 + PITR, TLS Kafka/Event Hubs, S3/Blob/MinIO WORM Object Lock, KMS/Key Vault/OpenBao, IRSA/Workload Identity, and bootstraps **Per-Customer In-Cluster Argo CD**.
   - Every provider exports the exact same standardized outputs (`cell_endpoints`, `secret_store_config`, `argocd_bootstrap_info`).
2. **Layer 2 — Stateless Utility Cell GitOps (`charts/integrena-cell/` + `gitops/argocd/`, Helm v3 OCI + Argo CD):**
   - Per-Customer In-Cluster **pull-only** Argo CD (zero inbound K8s API ports, 1-customer blast radius, full Argo CD Web UI for Sync, Diff, Promote, and one-click Rollback).
   - Universal `integrena-cell` Helm chart deploys identical Restricted PSS pods (`api`, `web`, `stream-worker` with HPA/KEDA, `critical-worker` with HPA, `default-worker`, `batch-worker`, optional dynamic `egress-<slug>-worker` pools, `db-migrator` PreSync hook, ESO `ExternalSecret`s, Zero-Trust default-deny `NetworkPolicy` bulkheads, optional `sftpgo`, `polaris`, and Prometheus `ServiceMonitor`/`PrometheusRule`).

## Multi-Cloud & On-Premises Mapping Matrix

| Capability | AWS (`providers/aws`) | Azure (`providers/azure`) | GCP (`providers/gcp`) | On-Prem / Air-Gap (`providers/onprem`) |
|---|---|---|---|---|
| **Private K8s** | Private EKS + Managed Node Group (IMDSv2) | Private AKS + User Workload Node Pool | Private GKE + Shielded Workload Pool | OpenShift / RKE2 / K8s + Restricted PSS |
| **HA PostgreSQL 16** | RDS Multi-AZ + KMS + PITR 35d + Perf Insights | PostgreSQL Flexible Server (ZoneRedundant + TLS) | Cloud SQL Regional HA + Private Service Access | CloudNativePG Operator (`Cluster` CR) |
| **Storm Event Bus** | Amazon MSK (TLS 9094, KMS) | Event Hubs Kafka API (Private, TLS 1.2+) | Managed Kafka / Private Kafka Endpoint | Strimzi KRaft Operator (`Kafka` CR, TLS 9093) |
| **WORM Object Lock** | S3 Object Lock + SSE-KMS + Access Logs | ADLS Gen2 Immutability + Private Endpoint | GCS Bucket Lock + CMEK + Uniform Access | MinIO Operator (`Tenant` CR, Object Lock) |
| **Secrets / KMS** | AWS KMS CMK + Secrets Manager + IRSA | Key Vault (Private Endpoint + RBAC) + Workload ID | Cloud KMS CMEK + Secret Manager + Workload ID | OpenBao HA (Raft) + ESO `ClusterSecretStore` |
| **GitOps Delivery** | In-Cluster Pull-Only Argo CD | In-Cluster Pull-Only Argo CD | In-Cluster Pull-Only Argo CD | In-Cluster Pull-Only Argo CD + Air-Gap Mirror |

## Repository Layout
* `charts/integrena-cell/` — Universal SemVer OCI Helm chart + strict `values.schema.json` + Gateway API `HTTPRoute` / opt-in `Ingress` + `helm-unittest` suites + `ci/{dev,prod,onprem}-values.yaml` + `profiles/t{1,2,3,4}-*.yaml`.
* `charts/integrena-observability/` — Self-hosted OpenObserve HA + OTel Collector (`k8sobjects`, `kubeletstats`) + `kube-state-metrics` + OAuth2 Proxy Helm chart.
* `addons/` — Cluster-scoped L3 add-on configs grouped by function (`catalog.yaml`, `security/{kyverno,cert-manager,trivy-operator}`, `autoscaling/keda`, `backup/velero`, `operations/headlamp`).
* `gitops/argocd/` — Hardened Per-Customer In-Cluster Argo CD values, L5 cell & L3 platform `AppProject`, `Application`, and multi-env `ApplicationSet` templates.
* `providers/{aws,azure,gcp,oci,onprem}/` — Standardized OpenTofu (`>= 1.8.0`) provider modules, AWS L1 Karpenter reference, and On-Prem CR reference manifests (`providers/onprem/manifests/`).
* `terragrunt/` — DRY OpenTofu orchestration (`root.hcl`), isolated per-cell remote state (`<cell_id>/<env>`), and T1–T4 multi-cloud sizing profiles.
* `observability/` — OpenObserve dashboards-as-code (8 tabs incl. K8s & Crash Forensics), 12 proactive alerts-as-code, and stream retention policies.
* `scripts/ops/diag_bundle.py` — Air-gap-native, secret-scrubbed forensic diagnostic snapshot CLI.
* `airgap-bundle/` — Offline Cosign-signed OCI image + Helm chart + CycloneDX SBOM + `images.manifest` packager, verifier, and private-registry importer.
* `docs/` — Architecture, security, sizing, and lifecycle blueprints (see [infrastructure-lifecycle-and-delivery-taxonomy.md](./docs/architecture/infrastructure-lifecycle-and-delivery-taxonomy.md)).
* `infracost.yml`, `release-please-config.json`, `Justfile`, `Tiltfile`, `.pre-commit-config.yaml` — CI FinOps diffs, automated SemVer releases, and local `kind` developer DX.
* `tests/` — Static, schema, observability, L3 add-on, delivery automation, and diagnostic unit/contract tests (`pytest tests/`).
