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

    subgraph Layer2["Layer 2 — Stateless Cell (Pull-Only Flux CD v2)"]
      Flux["In-Cluster Flux CD v2<br/>(Pull-Only, Cosign OCI Verify, Zero Inbound Port)"]
      ESO["ExternalSecrets"]
      Mig["Helm pre-upgrade: Alembic Migration Job"]
      Work["API, Web, Workers & helm test Smoke Gate"]
    end
  end

  GHA -- "Short-Lived OIDC AssumeRole" --> Layer1
  Flux -- "Signed OCI Pull (Mode A/B Air-Gap)" --> CustRepo
  Flux -- "Signed OCI Chart Pull" --> InfraRepo
  Flux --> ESO --> Mig --> Work
  Work --> PG
  Work --> Kafka
  Work --> Obj
  ESO --> KMS
```

### Architecture Layers
1. **World 1 — Cloud Vendor IaC (`providers/{aws,azure,gcp,oci}/{foundation,data}/`, OpenTofu HCL):**
   - Strictly for cloud vendor resources (VPC/VNet, KMS/Key Vault, Private K8s EKS/AKS/GKE/OKE, Flux CD v2 bootstrap, and optional cloud-managed PaaS RDS/MSK/S3).
   - Skipped completely for Private Data Center / Air-Gapped / BYO-K8s deployments (**zero Terraform state files offline**).
   - Every cloud provider exports identical standardized outputs (`foundation_context`, `secret_store_config`, `gitops_bootstrap_info`, `cell_endpoints`, `data_security_outputs`).
2. **World 2 — Universal Kubernetes Platform (`gitops/flux/` + `charts/`, Flux CD v2 + Pure Helm v3 OCI):**
   - Owns **100% of everything inside Kubernetes** across all 9 deployment modes (AWS/GCP/Azure/OCI Managed, AWS/GCP/Azure/OCI Pure-K8s, and Private Data Center Pure-K8s) plus Hybrid mixes and future SaaS/non-SaaS apps:
     - `gitops/flux/infrastructure/` — Base L3 platform (Cert-Manager, ESO, Kyverno, Gateway API, Headlamp + offline Flux plugin, Velero).
     - `gitops/flux/data-services/` — Modular Pure-K8s L2 stateful stack (**OpenBao + CloudNativePG + Strimzi KRaft + MinIO WORM**, reconciled with `prune: false`). Turn ON for all 5 Pure-K8s modes, cherry-pick for Hybrid, or leave OFF for Cloud Managed PaaS.
     - `gitops/flux/observability/` & `gitops/flux/apps/integrena-cell/` — Independent per-cell monitoring + modular L5 apps (native Helm rollback + `helm test`, offline Cosign OCI verification, Mode B pure-OCI air-gap).

## Multi-Cloud & On-Premises Mapping Matrix

| Capability | AWS Managed (`providers/aws`) | Azure Managed (`providers/azure`) | GCP Managed (`providers/gcp`) | Pure K8s — Any Cloud / Private DC (`gitops/flux/data-services/`) |
|---|---|---|---|---|
| **Private K8s** | Private EKS + Managed Node Group (IMDSv2) | Private AKS + User Workload Node Pool | Private GKE + Shielded Workload Pool | OpenShift / RKE2 / K8s + Restricted PSS |
| **HA PostgreSQL 16** | RDS Multi-AZ + KMS + PITR 35d + Perf Insights | PostgreSQL Flexible Server (ZoneRedundant + TLS) | Cloud SQL Regional HA + Private Service Access | CloudNativePG Operator (`Cluster` CR) |
| **Storm Event Bus** | Amazon MSK (TLS 9094, KMS) | Event Hubs Kafka API (Private, TLS 1.2+) | Managed Kafka / Private Kafka Endpoint | Strimzi KRaft Operator (`Kafka` CR, TLS 9093) |
| **WORM Object Lock** | S3 Object Lock + SSE-KMS + Access Logs | ADLS Gen2 Immutability + Private Endpoint | GCS Bucket Lock + CMEK + Uniform Access | MinIO Operator (`Tenant` CR, Object Lock) |
| **Secrets / KMS** | AWS KMS CMK + Secrets Manager + IRSA | Key Vault (Private Endpoint + RBAC) + Workload ID | Cloud KMS CMEK + Secret Manager + Workload ID | OpenBao HA (Raft) + ESO `ClusterSecretStore` |
| **GitOps Delivery** | In-Cluster Pull-Only Flux CD v2 | In-Cluster Pull-Only Flux CD v2 | In-Cluster Pull-Only Flux CD v2 | In-Cluster Pull-Only Flux CD v2 + Pure-OCI Air-Gap |

## Repository Layout
* `charts/integrena-cell/` — Universal pure Helm OCI chart + strict `values.schema.json` + Gateway API `HTTPRoute` / opt-in `Ingress` + native `helm.sh/hook` migrations & `api-readyz-test` smoke gate + `helm-unittest` suites + `ci/{dev,prod,onprem}-values.yaml` + `profiles/t{1,2,3,4}-*.yaml`.
* `charts/integrena-observability/` — Self-hosted OpenObserve HA + OTel Collector (scraping `flux-system:8080/metrics`, `k8sobjects`, `kubeletstats`) + `kube-state-metrics` + OAuth2 Proxy pure Helm chart.
* `addons/` — Cluster-scoped L3 add-on configs with 100% `catalog.yaml` parity (`security/{kyverno,cert-manager,external-secrets,trivy-operator}`, `networking/gateway-api`, `autoscaling/keda`, `backup/velero`, `operations/headlamp` with offline Flux plugin).
* `gitops/flux/` — World 2 universal Kubernetes platform: hardened Flux CD v2 install (+ OpenShift SCC patch, zero-trust NetPol, scoped RBAC), same-namespace DAG, L3 `infrastructure/`, modular `data-services/{operators,clusters}/` (`prune: false` OpenBao + CNPG + Strimzi + MinIO WORM), L4 `observability/`, modular `apps/integrena-cell/` (dev/qa/prod overlays), and `notifications/`.
* `providers/{aws,azure,gcp,oci}/{foundation,data}/` — World 1 cloud-vendor-only 2-layer L1/L2 OpenTofu (`>= 1.8.0`) modules exporting `gitops_bootstrap_info` and `cell_endpoints`, plus AWS L1 Karpenter reference.
* `terragrunt/` — DRY cloud orchestration (`root.hcl`), isolated per-cell state (`<cell_id>/<env>`), T1–T4 sizing profiles, and `examples/{aws-managed,aws-pure-k8s}/` (skipped for Private DC / BYO-K8s).
* `observability/` — Cleanly separated declarative `specs/` (`alerts/cell_alerts.json` incl. 4 Flux alerts, `dashboards/cell_360/`, `retention/`) and `provisioner/` (`Dockerfile` + Python 3.13 provisioner).
* `scripts/ops/diag_bundle.py` — Air-gap-native, secret-scrubbed forensic diagnostic snapshot CLI with Flux CD v2 CRD collectors.
* `airgap-bundle/` — Offline Cosign-preserving (`cosign save` / `cosign load`) OCI image, signed Helm chart, and Mode B signed OCI config packager, verifier, and Harbor importer (`scripts/` + `manifests/images.txt.example`).
* `docs/` — Neutral `cell-*` architecture, Flux CD ADR-014, security, sizing, and lifecycle blueprints (see [docs/README.md](./docs/README.md)).
* `infracost.yml`, `release-please-config.json`, `Justfile`, `Tiltfile`, `.pre-commit-config.yaml` — CI FinOps diffs, automated SemVer releases, and local `kind` developer DX.
* `tests/` — 1:1 mirrored contract & unit test taxonomy (`tests/{addons,airgap,charts,gitops,observability,ops,providers}/`).
