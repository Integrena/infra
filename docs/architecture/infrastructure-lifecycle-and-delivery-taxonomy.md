# Infrastructure Lifecycle, Sizing Profiles, Delivery Taxonomy & Zero-Log-Scrolling SRE

> **Status:** Canonical Architectural Blueprint (Version 0 Standard)  
> **Scope:** Governs all Integrena Cells — both **Dedicated Single-Tenant Cells** (`tenancy_mode = "dedicated"`) and **Multi-Tenant Shared Tenant-Pool Cells** (`tenancy_mode = "multi_tenant"`) — across Cloud BYOC (`AWS` / `Azure` / `GCP` / `OCI`) and On-Premises / Air-Gapped (`RKE2` / `OpenShift`)  
> **Companion Docs:**  
> - [Cloud-Agnostic & On-Premises Deployment](./cloud-agnostic-and-onprem-deployment.md)  
> - [Cell Security & Isolation](./cell-security-and-isolation.md)  
> - [Flux CD v2 Per-Cell GitOps Architecture](./fluxcd-per-cell-gitops-architecture.md)  
> - [Cell Tiers, Sizing & OCI Cost Model](../sizing-and-cost/cell-tiers-and-oci-cost-model.md)  
> - [Organization-Wide CI/CD Standard](./cicd-standard.md)

---

## 1. Non-Negotiable Utility Boundaries (Zero-Patch Stack Selection Filter)

Every infrastructure component in Integrena must respect regulated utility boundaries **natively out of the box** — never by installing a cloud-SaaS or vendor-locked tool and patching/disabling half its features:

1. **Data Sovereignty & Air-Gap Native (NERC CIP):** Zero mandatory external SaaS control plane, zero public LLM calls, and zero public transparency-log lookups required inside the utility cluster at admission or runtime. One verification and observability architecture works identically in a cloud VPC and a 100% air-gapped substation/data center.
2. **Utility Owns Substrate (L1), Integrena Owns Cell (L5):** A utility's Kubernetes substrate (`EKS`, `AKS`, `GKE`, `OKE`, `OpenShift`, or `RKE2`) owns its CNI, node autoscaler, KMS/HSM, and managed DB HA/PITR. Integrena provides opinionated OpenTofu + Terragrunt reference blueprints for greenfield BYOC, but **never forces a utility to replace OpenShift OVN-Kubernetes or adopt single-cloud controllers inside the application layer**.
3. **Strict RBAC Boundary (L3 Cluster-Scoped vs. L5 Namespace-Scoped):** Cluster-scoped controllers (`ESO`, `Kyverno`, `cert-manager`, `Trivy Operator`, `KEDA`, `Velero`, `OTel Collector`) live strictly in **L3 (`addons/{security,autoscaling,backup}/`)** approved by utility IT. **`charts/integrena-cell/` (L5)** uses **only standard Kubernetes APIs** (`Deployment`, `Job`, `HPA`, `PodDisruptionBudget`, standard `networking.k8s.io/v1 NetworkPolicy`, `Gateway API` / opt-in `Ingress`, plus opt-in `ExternalSecret` / `ScaledObject`) so it runs identically even under namespace-admin-only RBAC.
4. **Zero Dual Architecture & Open Wire Protocols:** All telemetry flows through **OpenTelemetry (OTLP)** (defaulting to self-hosted **OpenObserve**, swappable to Grafana/Datadog/Splunk via one exporter config), all object storage uses the **S3 wire protocol** (Cloud S3/Blob/GCS or on-prem Ceph/NetApp/ECS/S3-compatible store), and all image admission verifies offline against a pinned **Cosign public key**.

---

## 2. The 6-Layer Lifecycle Architecture (Separated by Change Frequency & Blast Radius)

Never manage networking, stateful databases, cluster operators, sizing profiles, and daily application releases inside one monolithic state or one Helm chart. Every Integrena Cell (identified by `cell_id` + `tenancy_mode`: `dedicated` for regulated sovereign customers or `multi_tenant` for shared tenant-pool cells, with sibling multi-app charts under `charts/<app>/`) is decomposed into **6 isolated lifecycle layers**:

```mermaid
flowchart TD
  L1["L1 · Utility Substrate & Foundation<br/>VPC/VNet, IAM/OIDC, KMS/HSM, K8s Cluster, Provider CNI & Node Autoscaler<br/>OpenTofu + Terragrunt (state: foundation) · 1-2x/yr"]
  L2["L2 · Stateful Data Core<br/>PostgreSQL 16 (PITR), Kafka/MSK/Strimzi, S3 WORM Object Store, Temporal, OpenBao/KMS<br/>OpenTofu + Terragrunt (state: data) / K8s Operators · Quarterly"]
  L3["L3 · Cluster Add-Ons (Cluster-Scoped, 100% Self-Hosted)<br/>Flux CD v2, ESO, Kyverno, cert-manager, Trivy Operator, KEDA, Gateway API, OTel + OpenObserve, Headlamp, Velero<br/>Flux Kustomization & HelmRelease (addons/catalog.yaml)"]
  L4["L4 · T-Shirt Sizing Profiles & Portable Elasticity<br/>Declarative Presets (T1 Small / T2 Mid / T3 Large / T4 Mega)<br/>Portable Pod Scaling (HPA + KEDA) · Provider-Native Node Scaling (L1)"]
  L5["L5 · Application & Solution Delivery (Namespace-Scoped, Standard K8s APIs)<br/>integrena-api, integrena-runtime workers, integrena-web, apps/nova, cell flows<br/>Per-Cell Flux CD v2 + Pure Helm (charts/integrena-cell) · Daily / Weekly"]
  L6["L6 · Day-2 Ops, Offline Supply-Chain Governance, Zero-Log-Scrolling SRE & DR<br/>Kyverno Offline Cosign, Trivy Operator, cert-manager, OpenObserve Alerts, diag_bundle.py, Velero + PG PITR"]

  L1 --> L2 --> L3 --> L5
  L4 -. "parameterizes" .-> L1
  L4 -. "parameterizes" .-> L2
  L4 -. "scales" .-> L5
  L6 -. "governs & diagnoses" .-> L1
  L6 -. "governs & diagnoses" .-> L2
  L6 -. "governs & diagnoses" .-> L3
  L6 -. "governs & diagnoses" .-> L5
```

### Layer 1 — Utility Substrate & Foundation (Landing Zone)
- **Purpose:** Immutable network, identity, encryption, and Kubernetes cluster substrate (`1–2×/year`, highest blast radius).
- **Resources Owned:** VPC/VNet, private subnets, PrivateLink/DirectConnect/VPN, IAM/OIDC federation, KMS/HSM keys, Kubernetes control plane (`EKS` / `AKS` / `GKE` / `OKE` on cloud; `RKE2` / `OpenShift` on-prem), **Provider-Native CNI** (**Cilium + Hubble** recommended default for greenfield RKE2/BYOC; native OVN-K / VPC CNI / Dataplane V2 respected when utility brings existing clusters), and **Provider-Native Node Autoscaling** (**Karpenter** on AWS EKS, **AKS NAP** on Azure, **GKE NAP** on GCP, **Cluster Autoscaler** on OCI, fixed hardware capacity pools on bare metal).
- **Tooling & State:** **OpenTofu + Terragrunt** (`providers/{aws,azure,gcp,oci}` orchestrated by `terragrunt/`) with isolated per-layer remote state, **Infracost** CI PR spend diffs, and mandatory CAB manual approval before production apply. Skipped completely for Private Data Center / Air-Gapped / BYO-K8s deployments.

### Layer 2 — Stateful Data Core
- **Purpose:** Durable persistence isolated from both L1 networking and L5 daily app deploys.
- **Resources Owned:** PostgreSQL 16 (Managed RDS/Flexible/CloudSQL/HeatWave or **CloudNativePG** on-prem with WAL PITR), Kafka-protocol bus (MSK / Event Hubs / OCI Streaming or **Strimzi** on-prem), **S3-compatible WORM Object Storage** (S3 / Blob / GCS or utility's Ceph / NetApp StorageGRID / Dell ECS / self-hosted S3 store), Temporal persistence, and Secret Store (Cloud KMS / **OpenBao**).
- **Tooling & State:** **OpenTofu + Terragrunt** (`providers/{aws,azure,gcp,oci}/data`) for cloud-managed PaaS, **or** **Flux CD v2** (`gitops/flux/data-services/{operators,clusters}/`, reconciled with `prune: false`) for Pure-Kubernetes deployments across AWS/GCP/Azure/OCI Pure-K8s, Hybrid mixes, and Private Data Center Air-Gap clusters.

### Layer 3 — Cluster Platform Add-Ons (Cluster-Scoped, Utility-IT Approved)
- **Purpose:** Adding or removing self-hosted infrastructure capabilities declaratively per utility via Git toggles (`addons/catalog.yaml`) without touching L1/L2 state or polluting L5 `charts/integrena-cell/`.
- **Components (All 100% Self-Hosted & Air-Gap Native):**
  - **GitOps:** Per-cell **Flux CD v2** (`gitops/flux/` — pull-only, offline Cosign OCI verification, Mode A Private Git + OCI and Mode B 100% Pure OCI zero-Git air-gap).
  - **Secrets & TLS/mTLS:** **External Secrets Operator (ESO)** + **`cert-manager`** (automated TLS/mTLS backed by OpenBao/Vault PKI, utility internal CA, or ACME).
  - **Supply-Chain & Runtime Security:** **Kyverno** (offline Cosign public-key signature verification + Restricted PSS enforcement) + **Trivy Operator** (in-cluster CVE & CIS scanning with offline DB mirror support).
  - **Networking & Autoscaling:** **Kubernetes Gateway API** controller (utility's choice: Envoy Gateway, Cilium, OpenShift Router, Cloud Gateway) + **KEDA** (Kafka lag & queue autoscaling).
  - **Observability & Cluster DR:** **OTel Collector** + **OpenObserve** (`charts/integrena-observability/`) + **Velero** (strictly scoped to K8s cluster objects & non-DB PVCs backed up to local S3).
  - **Optional Analytics / Lakehouse:** ClickHouse (for `apps/nova`) and Apache Polaris Iceberg REST Catalog.

### Layer 4 — T-Shirt Sizing Profiles & Portable Elasticity
- **Rule — Zero Blueprint Duplication:** Maintain **one parameterized blueprint** driven by **4 declarative sizing profiles** (`charts/integrena-cell/profiles/t{1,2,3,4}-*.yaml` and `terragrunt/profiles/t{1,2,3,4}-*.hcl`) aligned 1:1 with [cell-tiers-and-oci-cost-model.md](../sizing-and-cost/cell-tiers-and-oci-cost-model.md):

| Profile | Utility Meter Band | Foundation & Data Core (L1–L2) | Enabled Platform Add-Ons (L3) | Scaling Strategy (L4) |
| :--- | :--- | :--- | :--- | :--- |
| **T1 — Small** | `< 250K` meters (Dev / Municipal) | Single-region minimal HA, shared worker pool, Postgres + Kafka + S3 | Core (`Flux CD v2`, `ESO`, `cert-manager`, `Kyverno`, `OTel + OpenObserve`, `Headlamp`, `Gateway API`) | Fixed replicas + API HPA |
| **T2 — Mid-Size** | `250K – 2M` meters (Regional) | Multi-AZ HA, dedicated `api` + `worker` pools, managed RDS/Kafka | Core + `KEDA` + `Trivy Operator` + `Velero` | API HPA + KEDA burst workers |
| **T3 — Large** | `2M – 15M` meters (Tier-1 IOU) | Dedicated high-RAM AMI pool, `<5s` Outage pool, per-HES Egress pools | Full T2 + `Polaris` + `ClickHouse` | API HPA + KEDA + L1 Provider Node Autoscaling |
| **T4 — Mega / Sovereign** | `15M+` meters (National / Multi-OpCo) | Multi-AZ + Cross-Region DR, dedicated HSM, dedicated Kafka & ClickHouse clusters | Full T3 + `Air-Gap Bundle` + optional private intra-utility `RKE2/Rancher` | Full elastic pools + per-vendor rate-limited egress bulkheads |

- **Two-Level Elasticity:**
  1. **Portable Pod-Level Scaling (L4/L5 — Identical Everywhere):** Kubernetes **HPA** scales `cell-api` and `critical` workers; **KEDA** scales `stream` (and burst) workers directly from Kafka consumer lag.
  2. **Provider-Native Node-Level Scaling (L1 — Cloud Boundary):** **Karpenter** (AWS EKS), **AKS NAP** (Azure), **GKE NAP** (GCP), **Cluster Autoscaler** (OCI), or fixed bare-metal node pools (On-Prem/Air-Gap).

### Layer 5 — Application & Solution Delivery (Namespace-Scoped, 100% Standard K8s)
- **Purpose:** Frequent, low-blast-radius rollout of Integrena platform services, SaaS apps, and customer-specific workflows (`daily` / `weekly`).
- **Workloads Owned:** `integrena-api`, `integrena-runtime` workers (`stream`, `critical`, `default`, `batch`, `egress.*`), `integrena-web`, `apps/nova`, `cell-<cell-id>` workflow images, and the automated Alembic PreSync migration job (`python -m runtime.migrate upgrade heads`).
- **Rollout & Routing Standard:** Standard Kubernetes **`Deployment`** (`RollingUpdate`, `maxUnavailable: 0`, `maxSurge: 1`, strict `/readyz` probes, `PodDisruptionBudget`) + **Flux CD v2** native Helm rollback (`remediateLastFailure`, `helm test` gate) + `dev → qa → uat → prod` rings. Routing uses **Kubernetes Gateway API (`HTTPRoute`)** as the default with a clean opt-in standard **`Ingress`** toggle for older clusters without Gateway API CRDs.

### Layer 6 — Day-2 Operations, Offline Supply-Chain Governance, DR & FinOps
- **Unified Offline-Native Supply-Chain Verification:** CI signs every OCI image and Helm chart with **Cosign using a dedicated KMS signing key** (producing verifiable signatures & offline bundles). **Kyverno** verifies against the pinned **`cosign.pub`** locally inside the cluster with **zero outbound internet calls** (no public Rekor dependency). **Trivy Operator** continuously scans running pods using a mirrorable offline CVE DB.
- **Explicit DR Responsibility Split:**
  - **Stateful Data DR (L2):** Owned natively by **PostgreSQL PITR / WAL archiving** (RDS or CloudNativePG) + **S3 WORM Cross-Region / Cross-Site Replication** + **Kafka MirrorMaker 2 / managed replication**.
  - **Stateless Workload Recovery (L5):** **GitOps (Flux CD v2)** reconstructs all stateless deployments deterministically from signed OCI/Git sources.
  - **Cluster & Non-DB PVC DR (L6):** **Velero** backs up Kubernetes cluster manifests and non-database PVCs (e.g., SFTPGo/OpenObserve local state) to the local S3-compatible store — explicitly excluding live PostgreSQL/Kafka volumes.
- **Automated Releases & FinOps:** **Release Please** automates Conventional-Commit SemVer releases; **Infracost** posts automated monthly cloud cost diffs on OpenTofu / Terragrunt PRs strictly in CI.

---

## 3. Single-Tenant Sovereignty & Cluster Management Decision (Rancher + RKE2 vs. KubeSphere)

### Non-Negotiable Rule: Zero Cross-Utility Control Planes
Every utility runs inside its own isolated VPC, sovereign cloud, or air-gapped data center. **Integrena NEVER runs a central shared Rancher or Kubernetes control plane spanning multiple utility customers.**
- **Cross-cell delivery model:** Pull-based GitOps and immutable, Cosign-signed artifacts (`integrena-api`, `integrena-runtime`, `charts/integrena-cell`, `airgap-bundle/`). Each cell pins approved SemVer + SHA-256 digests, and **each cell's own internal Flux CD v2** reconciles across *that cell's own* `dev → qa → uat → prod` rings.

### Per-Utility Cluster Provisioning Standard

| Platform | Decision | Exact Scope (Strictly Inside ONE Utility) |
| :--- | :--- | :--- |
| **Cloud Managed K8s (`EKS` / `AKS` / `GKE` / `OKE`) via OpenTofu + Terragrunt** | **Primary Standard (Cloud BYOC)** | OpenTofu + Terragrunt provision each customer's `dev`/`qa`/`uat`/`prod` clusters natively, and that cell's internal **Flux CD v2** manages deployments. **No Rancher required.** |
| **RKE2 + Optional Private Rancher *(Management Plane Only)*** | **Standard for On-Prem / Air-Gapped Utilities** | When a customer provides bare-metal Linux VMs with no managed K8s, **RKE2** (FIPS 140-2, CIS-hardened, air-gap tarball native, Cilium default) is the standard distro. An optional **private per-customer Rancher instance** inside that data center may manage *that customer's own* RKE2 clusters (K8s upgrades, etcd backups, internal IT OIDC RBAC). **Strict boundary:** never share across customers, never use Rancher Fleet (keep **Flux CD v2**), and never enable Rancher's bundled Prometheus/Grafana (keep **OTel + OpenObserve**). |
| **Red Hat OpenShift (Customer-Managed)** | **Supported Natively (BYOC On-Prem)** | Respect OpenShift OVN-Kubernetes, Restricted-v2 SCC (`flux-openshift-scc-patch.yaml`), and OpenShift Router/Gateway API natively — zero CNI replacement or custom CRD requirements in `charts/integrena-cell/`. |
| **KubeSphere** | **Explicitly Rejected** | Monolithic PaaS colliding with GitHub Actions, Flux CD v2, OTel/OpenObserve, and single-tenant cell sovereignty. |

---

## 4. Zero-Log-Scrolling SRE & DevOps Diagnostics (`< 5 min` MTTD)

**Design Mandate:** DevOps and SRE engineers must never scroll through raw pod logs for days to find root cause — AND zero telemetry or diagnostic logs may ever leave the utility boundary to external SaaS portals or public LLM APIs.

### 4.1 Five-Pillar In-Cell Instant Root-Cause Architecture

| Pillar | What DevOps Sees Immediately (Zero Log Grep, Zero SaaS) | Concrete Tooling |
| :--- | :--- | :--- |
| **1. Persistent K8s Event & Telemetry Spine** | 30-day retention of `k8s_events` (eliminating Kubernetes's 1-hour event TTL) correlated with OTel traces, metrics, and structured JSON logs via `trace_id`, `workflow_id`, `batch_id`, `tracking_id`, and typed `error_code` + `remediation_hint` | **OTel Collector** (`k8sobjects`, `k8s_cluster`, `kubeletstats`, `hostmetrics`) → **OpenObserve** (100% OTel-decoupled; swappable to Grafana/Datadog/Splunk via one exporter) |
| **2. Pre-Failure Proactive Alerting** | Alerts fire *before* outage on node disk fill (`> 75%`), PVC capacity (`> 80%`), `CrashLoopBackOff`, `OOMKilled`, PG connection saturation, Kafka lag/DLQ, API 5xx, `cert-manager` TLS expiry (`< 14 days`), and Flux GitOps failures/rollbacks/Cosign mismatches, each embedding an explicit `remediationHint` | **OpenObserve Alerts-as-Code** (`observability/specs/alerts/cell_alerts.json`) + Flux `notification-controller` local webhook |
| **3. 360° Pre-Provisioned Forensics Dashboards** | 8 automated OpenObserve tabs covering Overview, Kafka/Redpanda, PostgreSQL, ClickHouse, Temporal, Storage/Ingress, Keycloak/API, and **K8s & Crash Forensics** (with 1-click drilldown SQL into `k8s_events` and `_o2_dbm_server`) | **OpenObserve Dashboard Compiler** (`observability/specs/dashboards/cell_360/`) |
| **4. Single-Pane Visual GitOps & Instant Rollback** | Live Flux `HelmRelease`, `Kustomization`, and `OCIRepository` status + manual reconcile/suspend inside the cell's OIDC-protected Kubernetes UI, paired with automatic Helm SDK rollback | **Per-Cell Headlamp UI + Offline Flux Plugin** + `flux` CLI |
| **5. Air-Gap Forensic Snapshot (`diag_bundle.py`)** | One read-only command captures a secret-scrubbed, zero-PII JSON forensic bundle (Warning K8s events, CrashLoop/OOMKill pods + previous container logs, Node DiskPressure/MemoryPressure, PVC phases, cert-manager readiness, Flux CRD status & findings) for offline support | **`scripts/ops/diag_bundle.py`** (100% stdlib Python 3.13, strict regex secret/PEM/token scrubbing) |

---

## 5. Locked Boundary-Native Version-0 Stack

| Boundary | Tools | Responsibility |
| :--- | :--- | :--- |
| **CI, Release & Local Dev Boundary** *(Never inside utility cluster)* | **GitHub Actions** (SHA-pinned), **Cosign** (KMS key + offline verification), **Trivy**, **Semgrep**, **SBOM**, **Infracost**, **Release Please**, **`helm-unittest`**, **`kubeconform`**, **ShellCheck**, **`actionlint`**, **`kind`**, **Tilt**, **`k9s`**, **`just`**, **`pre-commit`** | Supply-chain signing, CVE/secret/IaC gates, PR cost diffs, automated SemVer releases, and 2–5s local `kind` iteration |
| **L1 — Utility Substrate** *(Utility-owned or OpenTofu/Terragrunt greenfield)* | **OpenTofu + Terragrunt**, Cloud K8s (`EKS`/`AKS`/`GKE`/`OKE`) or **RKE2** *(+ optional private per-utility Rancher)* / **OpenShift**, Provider-native CNI (**Cilium + Hubble** greenfield default), Provider-native Node Autoscaler (**Karpenter** on AWS, **NAP** on AKS/GKE, **Cluster Autoscaler** on OCI, fixed pools on-prem) | Cloud/on-prem VPC, IAM/OIDC, KMS/HSM, cluster baseline, and isolated per-layer IaC state |
| **L2 — Stateful Data Core** | **OpenTofu + Terragrunt** (cloud) or **CloudNativePG**, **Strimzi**, **S3-Compatible Object Store**, **OpenBao** (on-prem); **PostgreSQL PITR** + **S3 WORM** | Durable data engines with isolated blast radius and native engine-level DR |
| **L3 — Cluster Platform Add-Ons** *(Cluster-scoped, 100% self-hosted)* | **Flux CD v2**, **ESO**, **`cert-manager`**, **Kyverno** (offline `cosign.pub`), **Trivy Operator** (offline CVE DB), **KEDA**, **Gateway API** controller, **Headlamp** (+ offline Flux plugin), **OTel Collector + OpenObserve**, **Velero** (K8s/non-DB PVCs) | Declarative cluster capabilities strictly decoupled from L5 app chart |
| **L5 — Portable Cell Chart** *(Namespace-scoped `charts/integrena-cell/`)* | **Helm** (`Deployment`, `Job`, `HPA`, `PodDisruptionBudget`, standard `NetworkPolicy`, **Gateway API `HTTPRoute`** + opt-in `Ingress`, opt-in `ExternalSecret`/`ScaledObject`) + **`diag_bundle.py`** | Runs identically across EKS, AKS, GKE, OKE, OpenShift, RKE2, and air-gapped bare metal |

### Explicitly Excluded (Boundary Violations or Redundant Complexity)
- **Robusta + HolmesGPT:** Core value relies on a cloud SaaS UI (`platform.robusta.dev`) and external LLM APIs — violates NERC-CIP air-gap sovereignty. Replaced natively by OTel `k8sobjects` + OpenObserve alerts + `diag_bundle.py`.
- **Argo CD / Argo Rollouts (in V0):** Replaced cleanly by **Flux CD v2** (zero dual GitOps stack; eliminates per-cell Redis/Dex/UI surface and adds native Helm rollback + Mode B zero-Git OCI air-gap). Standard K8s `Deployment` (`maxUnavailable: 0`, strict `/readyz`, PDB, `helm test`) + Flux rings satisfy V0 with zero extra rollout CRDs.
- **KubeSphere & Cross-Utility Rancher / Fleet:** Collide with Single-Tenant Cell Sovereignty, GitHub Actions, Flux CD v2, and OTel/OpenObserve.
- **Legacy `ingress-nginx` as default:** Retiring upstream; superseded by Kubernetes Gateway API (`HTTPRoute`), with standard `Ingress` kept only as an opt-in compatibility toggle.

---

## 6. Clean Extensibility Path (V1 → V2 → Mega Utilities Without Rewrites)

| Future Requirement | Clean Extension Point (Zero Changes to L5 Core Architecture) |
| :--- | :--- |
| **Private AI Incident Triage** | Point the utility's own private LLM (AWS Bedrock PrivateLink, Azure OpenAI Private Endpoint, or local vLLM) at `diag_bundle.py` JSON + OpenObserve API. |
| **Canary Percentage Traffic Splitting** | Enable **Argo Rollouts** as an opt-in L3 add-on paired with strict Expand-and-Contract migrations. |
| **Enterprise SIEM / APM Integration** | Add or swap one **OTel Collector** exporter in L3 (Splunk, Datadog, Dynatrace, Grafana Enterprise). |
| **Transparent Cluster-Wide mTLS / Service Mesh** | Enable **Cilium WireGuard** or **Istio Ambient** at L1/L3 without sidecar rewrites. |
| **Active-Passive / Multi-Region DR (`T4 Mega`)** | Extend L1/L2 Terragrunt with cross-region PG replication, S3 replication, and DNS failover. |
| **Additional SaaS Apps (`apps/nova`, etc.) & Multi-Tenant Pools** | Deploy sibling pure Helm charts (`charts/<app>/`) as Flux `HelmRelease`s onto the same L1–L3 cell foundation, and set `tenancy_mode = "multi_tenant"` with pull-only Flux fleet repos and OTel remote export into centralized SaaS observability. |
