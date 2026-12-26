# Flux CD v2 Per-Cell GitOps Architecture & Design Specification

> **Status:** Approved Architecture & Design Blueprint — Rev 3 (10/10 Flux CD v2 Architecture + Gold Standard `infra` Repository Taxonomy · Version 0 Standard — Zero Dual Stack)  
> **Decision Record:** `ADR-014` — Flux CD v2 as the Canonical GitOps Engine  
> **Scope:** Primary: Sovereign Single-Tenant Cells (`tenancy_mode: dedicated`, majority **On-Premises / Air-Gapped** + Cloud BYOC) · Extensible: Future Cloud Multi-Tenant SaaS Fleets (`tenancy_mode: multi_tenant`)  
> **Operating Reality:** Operated by **Integrena’s own DevOps/SRE team**; majority **on-prem air-gapped** deployments with independent per-customer deployment, versioning, and monitoring (zero cross-customer central hub)  
> **Companion Specs & Agent Standards:**  
> - [infrastructure-lifecycle-and-delivery-taxonomy.md](./infrastructure-lifecycle-and-delivery-taxonomy.md)  
> - [cloud-agnostic-and-onprem-deployment.md](./cloud-agnostic-and-onprem-deployment.md)  
> - [cell-security-and-isolation.md](./cell-security-and-isolation.md)  
> - [infra/.agents/AGENTS.md](../../.agents/AGENTS.md) & [infra/.agents/skills/infra-architect/SKILL.md](../../.agents/skills/infra-architect/SKILL.md) *(Updated)*

---

## 1. Executive Summary & Architectural Decision Record (ADR-014)

### 1.1 Context & Problem Statement
Integrena deploys **sovereign, single-tenant cells**—the majority running **on-premises in air-gapped utility data centers** and operated by **Integrena’s own DevOps/SRE team**. Each regulated customer owns an independent cluster, independent upgrade cadence, and independent monitoring stack, with **zero centralized hub** pushing workloads across customers.

Under this operating reality, Argo CD introduces unnecessary operational, CVE, and resource overhead inside every air-gapped site (API server, Web UI, Dex OIDC broker, Redis, cluster-admin sync surface) for a Click-to-Sync web UI that Integrena's CLI-native DevOps team does not need, while lacking three capabilities critical to regulated Helm-first and air-gapped utility deployments:
1. **Native Helm SDK lifecycle & automatic rollback** (Argo CD shells out to `helm template` and applies raw manifests, losing real Helm release history, `helm test` gates, and atomic `helm rollback` remediation during on-site air-gapped upgrades).
2. **Built-in offline cryptographic artifact verification** (verifying Cosign-signed OCI Helm charts and config bundles before reconciliation without internet transparency-log lookups).
3. **OCI-only zero-Git air-gap delivery (Primary On-Prem Air-Gap Path)** — many NERC CIP air-gapped utilities approve an internal Harbor/Artifactory/Nexus OCI registry but will not stand up and patch a mirror Git server solely for deployment. Flux's native `OCIRepository` eliminates the internal Git server requirement altogether.

### 1.2 Decision
Adopt **CNCF Graduated Flux CD v2** as the **sole canonical in-cell GitOps engine** inside L3 (`flux-system`) across all Integrena cells:
- **Pure V0 Discipline (Zero Dual Stack):** Completely replace `infra/gitops/argocd/` with `infra/gitops/flux/`. Remove all `argocd.argoproj.io/*` annotations and `useArgoPreSyncHook` / `useArgoPostSyncHook` toggles from L5 charts so `charts/integrena-cell/` and `charts/integrena-observability/` become **100% pure, GitOps-engine-agnostic standard Helm charts**.
- **Independent Per-Cell Monitoring & Day-2 Visibility:** Pair Flux’s headless controllers with each cell’s existing **OTel Collector + OpenObserve** stack (metrics + push alerts via `notification-controller`) and the official **Headlamp Flux Plugin** (reusing Headlamp’s existing OIDC RBAC pass-through with zero extra SSO app or Redis).
- **Strong Versioning & NERC CIP Change Control:** Use SemVer image/chart automation strictly for `dev` cells, and enforce **exact pinned SemVer + immutable SHA-256 digest + offline Cosign verification + PR/window-gated promotion** for `qa`, `uat`, and `prod` cells.

### 1.3 Interoperability Guarantee (BYO-ArgoCD Customers)
Because `charts/integrena-cell/` and `charts/integrena-observability/` contain **zero Flux CRDs and zero GitOps-engine annotations**, any enterprise customer that already mandates its own existing Argo CD instance can still consume Integrena’s signed OCI Helm charts natively without Integrena maintaining dual GitOps manifests.

---

## 2. High-Level Per-Cell Architecture & Reconciliation Topology

Every customer cell runs an autonomous, pull-only Flux control plane inside `flux-system`. Zero inbound ports are opened to the cluster, and zero telemetry or credentials leave the customer boundary.

```mermaid
flowchart TD
  subgraph Artifacts["Upstream / Air-Gap Private Registries (Pull-Only)"]
    OCI_Charts["Signed OCI Helm Charts\n(integrena-cell, integrena-observability,\nL3 addon charts + Cosign sig)"]
    OCI_Config["Signed OCI Config Artifact\n(Air-Gap Mode B: values + overlays)"]
    Git_Repo["Customer Cell Config Repo\n(Standard Mode A: cell-id Git repo)"]
    Cosign_Pub["Pinned cosign.pub Secret\n(Offline Verification, Zero Rekor)"]
  end

  subgraph FluxSystem["Namespace: flux-system (Restricted PSS + Zero-Trust NetPol)"]
    SC["source-controller\n(OCIRepository / HelmRepository / GitRepository\n+ Offline Cosign Verify)"]
    KC["kustomize-controller\n(L3 Add-Ons, Policies, Config Overlays\n--no-cross-namespace-refs)"]
    HC["helm-controller\n(Native Helm SDK: HelmRelease,\npre/post hooks, helm test, auto-rollback)"]
    NC["notification-controller\n(Real-time Reconciliation & Rollback Alerts)"]
    IA["image-reflector & image-automation\n(DEV ONLY — Disabled in QA/UAT/PROD)"]
  end

  subgraph CellLayers["Reconciliation DAG (dependsOn Ordering)"]
    L3_Base["1. L3 Security & Secrets\ncert-manager, ESO, Kyverno"]
    L3_Ops["2. L3 Operations & DR\nHeadlamp + Flux Plugin, KEDA, Velero"]
    L3_Obs["3. L3/L6 Independent Monitoring\nintegrena-observability (OTel + OpenObserve)"]
    L5_Cell["4. L5 Application Cell\nintegrena-cell (API, Workers, Web, Migrator)"]
  end

  subgraph IndependentOps["Independent Customer Monitoring & Day-2 UI"]
    O2["Cell OpenObserve\n(Flux Metrics + Alerts + 360 Dashboard)"]
    Webhook["Customer Alert Sink\n(Teams / Slack / PagerDuty / ServiceNow)"]
    Headlamp["Cell Headlamp UI + Flux Plugin\n(OIDC RBAC Pass-Through, Zero Extra SSO)"]
    Diag["scripts/ops/diag_bundle.py\n(Offline Scrubbed Flux + K8s Forensics)"]
  end

  OCI_Charts --> SC
  OCI_Config --> SC
  Git_Repo --> SC
  Cosign_Pub -. "verifies offline" .-> SC

  SC --> KC
  SC --> HC
  IA -. "dev PR/commit only" .-> Git_Repo

  KC --> L3_Base
  HC --> L3_Base
  L3_Base -->|"dependsOn"| L3_Ops
  L3_Base -->|"dependsOn"| L3_Obs
  L3_Obs -->|"dependsOn"| L5_Cell
  L3_Ops -->|"dependsOn"| L5_Cell

  SC -. "OTel scrape :8080" .-> O2
  KC -. "OTel scrape :8080" .-> O2
  HC -. "OTel scrape :8080" .-> O2
  NC -->|"Alert + Provider"| Webhook
  NC -->|"Alert + Provider"| O2
  Headlamp -. "K8s API RBAC" .-> FluxSystem
  Diag -. "Read-only kubectl" .-> FluxSystem
```

### 2.1 Alignment with Integrena's 6-Layer Lifecycle Model

| Lifecycle Layer | Owned By | Flux CRD & Reconciler | Change Cadence |
| :--- | :--- | :--- | :--- |
| **L1 — Utility Substrate** | OpenTofu + Terragrunt (`foundation`) | *Out of scope for Flux* (bootstraps K8s + installs `flux-system` via Helm/Tofu) | 1–2x / year |
| **L2 — Stateful Data Core** | OpenTofu + Terragrunt (`data`) or On-Prem Operators | Optional Flux `HelmRelease` for on-prem CNPG / Strimzi / OpenBao operators (`dependsOn` before L3) | Quarterly |
| **L3 — Cluster Add-Ons** | `infra/gitops/flux/infrastructure/` | `Kustomization` + `HelmRelease` using `flux-addons-reconciler` SA | Monthly |
| **L4 — Sizing Profiles** | `charts/integrena-cell/profiles/t{1..4}-*.yaml` | Composed via `HelmRelease.spec.valuesFrom` (`ConfigMap` / `Secret` merge chain) | Per capacity event |
| **L5 — Application Cell** | `infra/gitops/flux/apps/` | `HelmRelease` (`integrena-cell`) using namespace-scoped `flux-cell-reconciler` SA | Daily / Weekly |
| **L6 — Governance, Monitoring & DR** | `infra/gitops/flux/observability/` + `notifications/` | `HelmRelease` (`integrena-observability`), Flux `Alert`/`Provider`, Velero schedules, `diag_bundle.py` | Continuous |

---

## 3. Strong Versioning, Environment Promotion & Change-Control Architecture

A core reason for choosing Flux is **deterministic, strongly versioned, auditable promotion** across independent customer environments without sacrificing automation in non-production rings.

### 3.1 Per-Environment Governance Matrix

| Control | `dev` Ring | `qa` / `uat` Ring | `prod` Ring (Regulated Utility) |
| :--- | :--- | :--- | :--- |
| **Chart Version Policy** | SemVer minor/patch range (`>=0.4.0 <0.5.0`) | Exact pinned SemVer (`0.4.2`) | Exact pinned SemVer + **immutable OCI digest** (`0.4.2@sha256:...`) |
| **Image Tag Policy** | `ImagePolicy` SemVer auto-update (`image-automation-controller` enabled) | Exact tag + SHA-256 digest via PR | Exact tag + SHA-256 digest via **CAB-approved signed Git PR** (`image-automation` **NOT installed**) |
| **Cosign Signature Gate** | Enforced (`cosign.pub`) | Enforced (`cosign.pub`) | **Mandatory fail-closed** (`cosign.pub` in `source-controller` AND Kyverno admission) |
| **Reconcile Interval** | `2m` | `5m` | `10m` (drift detection active; upgrades gated by PR / maintenance window) |
| **Maintenance Window Gate** | Auto-reconcile on merge | Auto-reconcile on PR merge | PR merge during CAB window **OR** `spec.suspend: true` toggled to `false` via auditable PR / `flux resume` |
| **Helm Upgrade Remediation** | `retries: 2`, `strategy: rollback`, `remediateLastFailure: true` | `retries: 3`, `strategy: rollback`, `test.enable: true` | `retries: 3`, `strategy: rollback`, `remediateLastFailure: true`, `test.enable: true`, `cleanupOnFail: true` |
| **Drift Detection** | `mode: enabled` (with HPA/KEDA ignore rules) | `mode: enabled` (with HPA/KEDA ignore rules) | `mode: enabled` (with HPA/KEDA ignore rules + immediate alert on unexpected drift) |

### 3.2 Promotion Flow Sequence (CI → Signed OCI → Independent Customer Cells)

```mermaid
sequenceDiagram
  autonumber
  participant CI as Integrena Release CI
  participant Reg as Signed OCI Registry (GHCR / Customer Mirror)
  participant Repo as Customer Cell Config Repo (cell-utility-a)
  participant Flux as Customer Cell Flux (source + helm controllers)
  participant K8s as Customer K8s Cell (integrena-prod)
  participant Ops as Cell OpenObserve & Alert Sink

  CI->>Reg: Push integrena-cell:0.4.2 chart + app images + Cosign KMS signature + SBOM
  Note over Repo: Utility Change Advisory Board (CAB) approves PR bumping chart + image digests
  Repo-->>Flux: Poll / Webhook detects signed commit on main
  Flux->>Reg: Fetch OCI chart + verify Cosign signature offline (cosign.pub)
  alt Cosign or Digest Verification Fails
    Flux->>Ops: notification-controller fires CRITICAL SourceVerificationFailed alert
    Note over Flux,K8s: Fail-closed — zero manifests applied
  else Signature Verified
    Flux->>K8s: Helm pre-upgrade hook runs Alembic DB migration Job
    alt Migration or Pod Readiness Fails
      Flux->>K8s: helm-controller executes native Helm rollback (remediateLastFailure)
      Flux->>Ops: notification-controller fires CRITICAL HelmRollbackTriggered alert
    else Rollout Healthy
      Flux->>K8s: Helm post-upgrade hook + helm test smoke verification
      Flux->>Ops: notification-controller emits INFO ReleaseSucceeded audit event
    end
  end
```

### 3.3 Native Helm Lifecycle Hooks & Real Smoke-Test Gate (Eliminating Argo CD Hook Shims)
Today, both charts carry dual hook conditionals (`useArgoPreSyncHook` / `useArgoPostSyncHook`) and `charts/integrena-cell/` has no `templates/tests/` smoke test. Because Flux's `helm-controller` embeds the real Helm v3 SDK, we eliminate all Argo CD annotations cleanly at V0 and wire a real post-upgrade verification gate:
- **[charts/integrena-cell/templates/db-migrator-job.yaml](../../charts/integrena-cell/templates/db-migrator-job.yaml):** Unconditionally render standard Helm hooks (`"helm.sh/hook": pre-install,pre-upgrade`, `"helm.sh/hook-weight": "-1"`, `"helm.sh/hook-delete-policy": before-hook-creation`) with revision-stamped Job name (`{{ .Release.Name }}-db-migrator-{{ .Release.Revision }}`).
- **`charts/integrena-cell/templates/tests/api-readyz-test.yaml` *(New)*:** Add a Restricted-PSS (`runAsNonRoot: true`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`) smoke-test Pod annotated with `"helm.sh/hook": test` and `"helm.sh/hook-delete-policy": before-hook-creation,hook-succeeded` that verifies `http://<release>-api:8000/readyz` inside the cell NetworkPolicy so `HelmRelease.spec.test.enable: true` actively gates automatic Helm rollback on unhealthy upgrades.
- **[charts/integrena-observability/templates/provisioner-job.yaml](../../charts/integrena-observability/templates/provisioner-job.yaml):** Unconditionally render `"helm.sh/hook": post-install,post-upgrade` and `"helm.sh/hook-delete-policy": before-hook-creation`.
- **All other templates in `charts/integrena-cell/templates/` & `charts/integrena-observability/templates/`:** Remove all `argocd.argoproj.io/sync-wave` annotations. Ordering across L3 add-ons, Observability, and Cell workloads is enforced declaratively via same-namespace `flux-system` `Kustomization` `dependsOn` + `spec.wait: true` + native Helm hook weights.

### 3.4 Cross-Layer DAG (`flux-system` Kustomizations) & Autoscaling-Safe `HelmRelease` Spec Standard
Because `--no-cross-namespace-refs=true` is enforced on both `kustomize-controller` and `helm-controller`, **cross-layer ordering (`L3 add-ons` → `L3 observability` → `L5 cell`) is declared strictly across same-namespace `Kustomization` objects inside `flux-system`** (each with `spec.wait: true`, `spec.serviceAccountName`, and `dependsOn` targeting sibling `Kustomization`s in `flux-system`). Inside `integrena-prod`, `HelmRelease/integrena-cell` has **zero cross-namespace references**, sets `crds: Skip` (respecting namespace-scoped `flux-cell-reconciler` RBAC), and uses Kustomize `configMapGenerator` (with immutable content-hash suffixes) so config edits trigger deterministic versioned Helm upgrades & rollbacks:

```yaml
# Same-namespace cross-layer ordering inside flux-system (100% compatible with --no-cross-namespace-refs=true)
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: cell-prod
  namespace: flux-system
spec:
  serviceAccountName: flux-cell-reconciler
  targetNamespace: integrena-prod
  interval: 10m
  wait: true
  timeout: 15m
  dependsOn:
    - name: infrastructure-addons
    - name: cell-observability
  sourceRef:
    kind: OCIRepository # or GitRepository in Mode A
    name: cell-prod-config
  path: ./apps/overlays/prod
  prune: true
---
# Namespace-scoped L5 HelmRelease inside integrena-prod (zero cross-namespace refs, crds: Skip)
apiVersion: helm.toolkit.fluxcd.io/v2
kind: HelmRelease
metadata:
  name: integrena-cell
  namespace: integrena-prod
  labels:
    integrena.io/env: prod
    integrena.io/lifecycle-layer: L5-cell
spec:
  serviceAccountName: flux-cell-reconciler
  interval: 10m
  timeout: 15m
  maxHistory: 10
  chartRef:
    kind: OCIRepository
    name: integrena-cell-chart
  install:
    createNamespace: false
    crds: Skip
    remediation:
      retries: 3
  upgrade:
    crds: Skip
    cleanupOnFail: true
    preserveValues: false
    remediation:
      retries: 3
      strategy: rollback
      remediateLastFailure: true
  test:
    enable: true
    ignoreFailures: false
  rollback:
    timeout: 10m
    cleanupOnFail: true
    recreate: false
  driftDetection:
    mode: enabled
    ignore:
      - paths: ["/spec/replicas"]
        target:
          kind: Deployment
          name: "^integrena-cell-(api|stream-worker|critical-worker)$"
  valuesFrom:
    # Generated via Kustomize configMapGenerator (immutable content-hash suffixes for atomic rollouts)
    - kind: ConfigMap
      name: integrena-cell-profile-values
      valuesKey: values-profile.yaml
    - kind: ConfigMap
      name: integrena-cell-base-values
      valuesKey: values-base.yaml
    - kind: ConfigMap
      name: integrena-cell-env-values
      valuesKey: values-prod.yaml
```

> [!IMPORTANT]
> **Why `chartRef -> OCIRepository` with `layerSelector`?**  
> Using `HelmRelease.spec.chartRef` pointing to a same-namespace `OCIRepository` (with `layerSelector.mediaType: application/vnd.cncf.helm.chart.content.v1.tar+gzip` and `operation: copy`) preserves the signed `.tgz` Helm chart layer intact while giving us **native offline Cosign signature verification (`spec.verify.provider: cosign`)** and **exact OCI digest pinning (`ref.digest`)** before `helm-controller` ever renders a single template.

---

## 4. Offline & Air-Gapped Supply-Chain Delivery Architecture

Integrena supports **two air-gap delivery modes** with identical cryptographic guarantees and zero outbound internet calls.

### 4.1 Two-Layer Offline Cryptographic Verification & Air-Gap Signature Preservation
1. **Layer A — Flux `source-controller` (Manifest & Chart Integrity):**
   Every `OCIRepository` in the cell configures offline key-based Cosign verification referencing a local Secret (`integrena-cosign-pub`, whose data key **MUST end in `.pub`**, specifically `data.cosign.pub`, with `matchOIDCIdentity` omitted so zero Fulcio/Rekor internet lookups occur). Production `OCIRepository` pins `ref.digest` (with optional `ref.tag` for human traceability; **never** `ref.semver` in Prod) and sets `layerSelector` for OCI Helm charts:
   ```yaml
   apiVersion: source.toolkit.fluxcd.io/v1
   kind: OCIRepository
   metadata:
     name: integrena-cell-chart
     namespace: integrena-prod
   spec:
     interval: 10m
     url: oci://registry.internal.utility.local/integrena/charts/integrena-cell
     layerSelector:
       mediaType: "application/vnd.cncf.helm.chart.content.v1.tar+gzip"
       operation: copy
     ref:
       tag: "0.4.2"
       digest: "sha256:REPLACE_WITH_APPROVED_CHART_DIGEST"
     secretRef:
       name: private-oci-pull-secret
     verify:
       provider: cosign
       secretRef:
         name: integrena-cosign-pub # Secret key: cosign.pub (offline KMS public key)
   ```
   *(Note: Mode B OCI config overlays omit `layerSelector` so `source-controller` extracts the Kustomize directory tarball cleanly for `kustomize-controller`.)*
2. **Layer B — Kyverno Admission Controller (Container Runtime Integrity):**
   Kyverno continues validating every container image signature (`integrena-api`, `integrena-runtime`, `integrena-web`, Flux controllers, L3 addons) against the exact same pinned `cosign.pub` before any pod can be scheduled.
3. **Byte-for-Byte Air-Gap Cosign Signature Preservation (`airgap-bundle/` Contract):**
   Raw `skopeo copy` (`oci-archive`) and re-running `helm push *.tgz` strip OCI Cosign `.sig` referrers and produce unsigned digests inside the customer's Harbor registry, which would cause both Flux and Kyverno to fail-closed offline. Therefore:
   - `airgap-bundle/build-bundle.sh` MUST export **signed OCI images, signed OCI Helm charts (published & signed by `release-chart.yml`), and Mode B signed OCI config artifacts** with their Cosign signatures attached via **`cosign save`** (preserving OCI artifact + `.sig` signature bundles intact alongside `SHA256SUMS` + `SHA256SUMS.sig` + CycloneDX SBOMs).
   - `airgap-bundle/import-to-private-registry.sh` MUST restore every image, Helm chart, and Mode B config artifact into Harbor/Artifactory/Nexus via **`cosign load`** (replacing unsigned `helm push *.tgz` re-packaging) so original Integrena KMS signatures and immutable digests survive air-gap transfer byte-for-byte.

### 4.2 Dual Air-Gap Topology Modes

| Mode | Customer Prerequisite | How Cell Config & Charts Arrive | Flux Source CRDs Used |
| :--- | :--- | :--- | :--- |
| **Mode A — Private Git + Private OCI** *(Cloud BYOC & Connected On-Prem)* | Internal Git (GitLab/GitHub Enterprise/Bitbucket) + Private OCI Registry (ECR/ACR/GAR/Harbor) | Customer merges PR in internal `cell-<id>` repo; `airgap-bundle` or mirror syncs signed OCI charts & images | `GitRepository` (cell values & Flux manifests) + `OCIRepository` (signed Helm charts) |
| **Mode B — 100% Pure OCI (Zero Git Server)** *(Strict Air-Gapped Utilities / Substations)* | **Only** a private OCI Registry (Harbor / Nexus / Artifactory) — **no internal Git server needed** | `airgap-bundle/build-bundle.sh` packages images + Helm charts + signed cell config OCI artifact (`flux push artifact`); `import-to-private-registry.sh` loads everything into Harbor | **Only `OCIRepository`** (both for signed Kustomize config overlays AND signed Helm charts) |

> [!TIP]
> **Air-Gap Differentiator:** Mode B eliminates the single most common friction point in air-gapped utility deployments—customers no longer have to stand up and patch an internal Git server just to run GitOps.

---

## 5. Zero-Trust Security, Least-Privilege RBAC & Network Bulkheads

### 5.1 Elimination of Cluster-Admin God Controllers
By default, GitOps controllers run with broad cluster permissions. Integrena enforces **strict multi-reconciler least privilege**:
1. **Controller Hardening Flags:**
   - `kustomize-controller`: `--no-cross-namespace-refs=true`, `--default-service-account=flux-restricted-noop` (forces every `Kustomization` to explicitly declare `spec.serviceAccountName`; any resource omitting it fails closed).
   - `helm-controller`: `--no-cross-namespace-refs=true`, `--default-service-account=flux-restricted-noop`.
   - `source-controller`: `--storage-adv-addr` bound strictly to ClusterIP; read-only root filesystem; tmpfs `/data` emptyDir with explicit `sizeLimit`.
2. **Scoped Reconciler ServiceAccounts (Aligned with L3 vs. L5 Boundary):**
   - `flux-addons-reconciler` (in `flux-system`): Scoped `ClusterRole` granting permissions strictly for approved L3 add-on API groups (`cert-manager.io`, `external-secrets.io`, `kyverno.io`, `velero.io`, `keda.sh`, `headlamp`). **Zero access to `secrets` in `integrena-*` app namespaces.**
   - `flux-observability-reconciler` (in `integrena-observability`): Strictly **Namespace-scoped `RoleBinding`** in `integrena-observability`.
   - `flux-cell-reconciler` (in `integrena-<env>`): Strictly **Namespace-scoped `RoleBinding`** limited to standard Kubernetes APIs (`Deployment`, `Job`, `Service`, `ConfigMap`, `HPA`, `PDB`, `NetworkPolicy`, `HTTPRoute`/`Ingress`, `ExternalSecret`, `ScaledObject`) inside `integrena-<env>`. **Zero `ClusterRoleBinding`.**

### 5.2 Restricted Pod Security Standard (PSS), OpenShift SCC Portability & Resource Envelope
The `flux-system` namespace is labeled `pod-security.kubernetes.io/enforce: restricted`. Every Flux controller container enforces:
- `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`, `seccompProfile.type: RuntimeDefault` *(enforced natively by the upstream `flux2` chart; an explicit OpenShift Kustomize/post-renderer patch `flux-openshift-scc-patch.yaml` clears `fsGroup: 1337` so OpenShift Restricted-v2 SCC assigns the namespace UID/fsGroup range cleanly)*.
- **Footprint Savings vs. Argo CD:** Running only the 4 core Flux controllers (`source`, `helm`, `kustomize`, `notification`) in Prod requires ~`350m CPU / 512Mi RAM` total requests (zero Redis, zero Dex, zero Web API server), versus ~`800m–1200m CPU / 1.5–2Gi RAM` for HA Argo CD.

### 5.3 Default-Deny Zero-Trust `NetworkPolicy` for `flux-system`
- **Ingress:**
  - Deny all by default.
  - Allow TCP `8080` strictly from `integrena-observability` OTel Collector pods (Prometheus `/metrics` scrape).
  - Allow TCP `9090` (`source-controller` artifact server) strictly from `kustomize-controller` and `helm-controller` inside `flux-system`.
  - Allow TCP `9090` (`notification-controller` internal event receiver) strictly from `source-controller`, `kustomize-controller`, and `helm-controller` inside `flux-system` *(mandatory so reconciliation, Cosign, and rollback alerts are never silently dropped)*.
  - Allow TCP `9292` (`notification-controller` webhook receiver) strictly from internal customer Git server CIDRs *(only when Mode A webhook mode is enabled; disabled in pure air-gap poll mode)*.
- **Egress:**
  - Deny all by default.
  - Allow intra-`flux-system` TCP `9090` between `source-controller`, `kustomize-controller`, `helm-controller`, and `notification-controller`.
  - Allow UDP/TCP `53` to `kube-system` CoreDNS.
  - Allow TCP `443`/`6443` to Kubernetes API server.
  - Allow TCP `443` (and `22` if SSH Git) strictly to configured Private OCI Registry & Git CIDRs.
  - Allow TCP `443`/`5080` strictly to cell-local OpenObserve & customer alert webhook endpoints.

---

## 6. Independent Per-Cell Monitoring, Alerting, Day-2 UI & Forensics

Because every customer cell owns its own monitoring stack, Flux integrates **natively and locally** into each cell’s telemetry and operations plane.

### 6.1 Visual Day-2 Operations: Headlamp + Official Flux Plugin (Zero Extra UI/SSO)
- Enable the official **Headlamp Flux plugin** (`@headlamp-k8s/flux`) inside [addons/operations/headlamp/values.yaml](../../addons/operations/headlamp/values.yaml) via an offline-baked plugin initContainer / air-gapped plugin image (so zero runtime `npm`/internet downloads occur in air-gapped cells!).
- **Security Preserved:** Headlamp continues to run with `clusterRoleBinding.create: false` and pure **OIDC RBAC pass-through**:
  - `cell-readonly` operators see live Flux `HelmRelease`, `Kustomization`, `OCIRepository`, and `GitRepository` status, revisions, and conditions across their permitted namespaces, with zero write capability.
  - `cell-ops-admin` engineers can trigger manual reconcile or emergency `suspend`/`resume` directly from Headlamp, audited natively in Kubernetes API audit logs under their individual OIDC identity.

### 6.2 Independent Per-Cell Metrics & Push Alerting (OTel → OpenObserve)
1. **Prometheus Metrics Collection (Zero Additional Prometheus Server):**
   - Configure the cell’s existing **OTel Collector** (`charts/integrena-observability/`) with a `prometheus` scrape job targeting `flux-system` pods on `:8080/metrics` (`gotk_reconcile_condition`, `gotk_reconcile_duration_seconds`, `gotk_suspend_status`, `controller_runtime_reconcile_errors_total`).
   - Metrics flow into the cell's local **OpenObserve** instance, powering a new **GitOps & Delivery Health** panel in the 360° Cell Dashboard (`observability/specs/dashboards/cell_360/`).
2. **Real-Time Event Push (`notification-controller`):**
   - Deploy Flux `Provider` + `Alert` CRs in `infra/gitops/flux/notifications/` routing `error` events (and `info` events for `HelmRelease` upgrades/rollbacks) directly to the cell's local webhook sink (Teams / Slack / PagerDuty / ServiceNow / OpenObserve webhook).
3. **Proactive Alerts-as-Code (`observability/specs/alerts/cell_alerts.json`):**

| Alert Name | Condition | Severity | Embedded `remediationHint` |
| :--- | :--- | :--- | :--- |
| `FluxReconciliationFailed` | `gotk_reconcile_condition{type="Ready",status="False"} == 1` for `5m` | `CRITICAL` | Inspect `flux get all -A` or Headlamp Flux view; check `k8s_events` and run `diag_bundle.py`. |
| `FluxHelmReleaseRollbackTriggered` | Flux `notification-controller` rollback event or `HelmRelease` `Released=False` | `CRITICAL` | Automatic Helm rollback engaged after failed upgrade/migration; inspect `db-migrator` logs before retrying release. |
| `FluxSourceVerificationFailed` | `OCIRepository` `SourceVerified=False` | `CRITICAL` | Cosign signature or SHA-256 digest mismatch! Block promotion and verify artifact provenance in private registry. |
| `FluxProdReconcilerSuspendedTooLong` | `gotk_suspend_status{namespace=~"integrena-prod|flux-system"} == 1` for `> 4h` | `HIGH` | Production Flux reconciler was left suspended past maintenance window; verify CAB status and resume. |

### 6.3 Air-Gap Forensic Bundle (`scripts/ops/diag_bundle.py`)
Update [scripts/ops/_collectors.py](../../scripts/ops/_collectors.py) and `diag_bundle.py` to replace Argo CD CRD inspection with Flux v2 CRD inspection across `flux-system`, `integrena-observability`, and `integrena-*`:
- Collect status + conditions + last applied revision/digest for `helmreleases.helm.toolkit.fluxcd.io`, `kustomizations.kustomize.toolkit.fluxcd.io`, `ocirepositories.source.toolkit.fluxcd.io`, and `gitrepositories.source.toolkit.fluxcd.io`.
- Emit typed diagnostic findings (`FLUX_RECONCILE_FAILED`, `FLUX_SOURCE_UNVERIFIED`, `FLUX_SUSPENDED`) with full secret/token regex scrubbing and zero PII.

### 6.4 Disaster Recovery (`addons/backup/velero/`)
- Update [addons/backup/velero/schedule-cell-dr.yaml](../../addons/backup/velero/schedule-cell-dr.yaml) to replace `argocd` with `flux-system`.
- **Cold-Rebuild RTO (`< 10 min`):** Even if `flux-system` is completely destroyed, bootstrapping Flux into a fresh cluster pointing at the customer's signed `OCIRepository` / `GitRepository` deterministically reconstructs L3 add-ons, L3 observability, and L5 workloads in dependency order (`dependsOn`) without manual sequencing.

---

## 7. Future Extensibility: Centralized Multi-Tenant Cloud SaaS Fleet & Monitoring

Choosing Flux CD v2 for independent air-gapped utility cells today does **not** lock Integrena out of centralized fleet management or centralized monitoring if Integrena launches a cloud-hosted **Multi-Tenant SaaS** product (`tenancy_mode: multi_tenant`) tomorrow. **One unified stack (`Flux CD v2` + `Pure Helm Charts` + `OpenTelemetry`) serves both models cleanly with zero dual architecture.**

### 7.1 Architectural Principle: Pull-Only Write Plane, Centralized Observability Strictly for SaaS
> **Keep every cluster pull-only (zero shared write-plane blast radius), and centralize observability & fleet visibility strictly across Integrena's own SaaS clusters—never across sovereign dedicated utility cells.**

```mermaid
flowchart LR
  subgraph SaaSFleet["Future Cloud SaaS Fleet (tenancy_mode: multi_tenant)"]
    FleetRepo["Central SaaS Fleet Repo / OCI\n(clusters/saas/staging, us-east, eu-west)"]
    subgraph Reg1["SaaS Region: us-east"]
      F1["Flux CD v2 (Pull-Only)"]
      O1["OTel Collector"]
    end
    subgraph Reg2["SaaS Region: eu-west"]
      F2["Flux CD v2 (Pull-Only)"]
      O2["OTel Collector"]
    end
    CentralObs["Central SaaS OpenObserve / Grafana\n+ PagerDuty / Slack Fleet Alerts"]
    CentralUI["Central Multi-Cluster Headlamp + Flux Plugin\n(or Flux Operator UI)"]
  end

  FleetRepo -->|"pull"| F1
  FleetRepo -->|"pull"| F2
  F1 -. "gotk_* metrics" .-> O1
  F2 -. "gotk_* metrics" .-> O2
  O1 -->|"OTLP remote export"| CentralObs
  O2 -->|"OTLP remote export"| CentralObs
  F1 -->|"notification-controller"| CentralObs
  F2 -->|"notification-controller"| CentralObs
  CentralUI -. "read-only fleet view" .-> Reg1
  CentralUI -. "read-only fleet view" .-> Reg2
```

### 7.2 Topology Comparison: Dedicated Air-Gapped Cell vs. Cloud SaaS Fleet

| Capability | Sovereign Air-Gapped Cell (`tenancy_mode: dedicated`) | Cloud Multi-Tenant SaaS Fleet (`tenancy_mode: multi_tenant`) | What Changes? |
| :--- | :--- | :--- | :--- |
| **GitOps Engine** | Per-cell **Flux CD v2** (pull from local Harbor OCI / internal Git) | Per-region **Flux CD v2** (pull from central SaaS OCI + Fleet Repo, or optional hub-and-spoke via `kubeConfig.secretRef`) | **Zero engine change** (same Flux CRDs & pure Helm charts) |
| **Fleet Matrix Promotion** | Customer-specific release bundle (`airgap-bundle/` or `cell-<id>` PR) | **Flux Operator `ResourceSet`** or CI matrix PRs across rings (`staging` → `us-east` → `eu-west`) | Pure declarative overlay composition |
| **Metrics, Logs & Traces** | Cell **OTel Collector** → **Local Cell OpenObserve** (100% zero egress) | Region **OTel Collector** → **Central SaaS OpenObserve** (or Mimir/Grafana) tagged with `cluster_id` & `region` | **1 Helm value** (OTel exporter endpoint) |
| **GitOps Alerts** | Flux `notification-controller` → **Customer-local webhook** | Flux `notification-controller` → **Central Integrena PagerDuty / Slack / OpenObserve** | **1 Flux `Provider` URL** |
| **Visual Fleet UI** | Cell **Headlamp + offline Flux plugin** (1 cluster) | **Central Headlamp + Flux plugin** (multi-cluster contexts) or **Flux Operator Web UI** | Single fleet control tower with zero Argo CD |

---

## 8. Target 10/10 `infra` Repository Taxonomy & Complete V0 Migration Blueprint

Following Integrena’s **Pure V0 Zero-Dual-Architecture** and **Zero-Dual-Taxonomy** rules, Argo CD is completely removed and all 6 structural taxonomy defects identified during the `/infra-architect` repo audit are resolved cleanly in lockstep.

### 8.1 Canonical 10/10 `infra/` Top-Level Taxonomy
```text
infra/
├── charts/                                    # L5 & L3 pure GitOps-agnostic Helm charts (native helm.sh/hook only)
│   ├── integrena-cell/                        # Includes templates/tests/api-readyz-test.yaml (real helm test gate)
│   └── integrena-observability/               # Standalone / Agent / Central OTel + OpenObserve (scrapes flux-system:8080)
├── gitops/flux/                               # Sole canonical GitOps engine (replaces gitops/argocd/ completely)
│   ├── README.md                              # Bootstrap, air-gap Mode A/B, CAB promotion & rollback runbook
│   ├── install/
│   │   ├── flux-instance-values.yaml          # Hardened Flux values (Restricted PSS UID 65534, --no-cross-namespace-refs, Prod excludes image-automation)
│   │   ├── flux-openshift-scc-patch.yaml      # OpenShift Restricted-v2 SCC strategic-merge patch (fsGroup: null)
│   │   ├── network-policy-flux-system.yaml    # Default-deny zero-trust ingress/egress bulkhead (incl. source:9090 & notification:9090 intra-NS)
│   │   └── rbac-reconcilers.yaml              # Scoped flux-addons-reconciler, flux-observability-reconciler, flux-cell-reconciler SAs & Roles
│   ├── clusters/
│   │   └── cell-template/
│   │       └── kustomizations-dag.yaml        # Same-namespace flux-system Kustomizations (infrastructure-addons -> cell-observability -> cell-prod)
│   ├── infrastructure/                        # L3 add-on HelmReleases + Kustomizations (Wave 1 security -> Wave 2 ops/DR)
│   ├── data-services/                         # L2 Pure-K8s stateful stack (prune: false; OpenBao, CNPG, Strimzi, MinIO WORM)
│   │   ├── operators/                         # Restricted-PSS namespace, Cosign OCIRepositories, and operator HelmReleases
│   │   └── clusters/{openbao,postgres,kafka,object-store}/  # 4 modular ON/OFF CR switches (Pure-K8s & Hybrid)
│   ├── observability/                         # Signed integrena-observability OCIRepository + HelmRelease
│   ├── apps/integrena-cell/                   # Modular product apps: base/ + overlays/{dev,qa,prod}/ (future SaaS apps sit alongside)
│   └── notifications/                         # Cell-local Provider + Alert (errors, Cosign failures, Helm rollbacks)
├── addons/                                    # L3 cluster-scoped add-ons (100% parity with catalog.yaml, uniform values.yaml + config/)
│   ├── catalog.yaml                           # In namespace: flux-system, flux: true across t1..t4
│   ├── security/                              # cert-manager/, external-secrets/, kyverno/, trivy-operator/
│   ├── networking/                            # gateway-api/ (closes catalog.yaml gap)
│   ├── autoscaling/                           # keda/
│   ├── backup/                                # velero/ (backs up flux-system, excludes PITR/Kafka)
│   └── operations/                            # headlamp/ (offline-baked Flux plugin, OIDC RBAC pass-through)
├── providers/                                 # World 1: Cloud Vendor IaC ONLY (uniform 2-layer L1 foundation/ + optional L2 data/)
│   ├── aws/{foundation,data,manifests}/       # Exports neutral gitops_bootstrap_info (replaces argocd_bootstrap_info)
│   ├── azure/{foundation,data}/               # Decomposed into SRP network.tf, kubernetes.tf, security.tf, storage.tf
│   ├── gcp/{foundation,data}/                 # Decomposed into SRP network.tf, kubernetes.tf, security.tf, storage.tf
│   └── oci/{foundation,data}/                 # Exports neutral gitops_bootstrap_info
├── terragrunt/                                # DRY cloud orchestration (root.hcl, profiles/t1..t4, examples/{aws-managed,aws-pure-k8s}/)
├── airgap-bundle/                             # First-class offline Cosign-preserving OCI delivery (Mode A & Mode B)
│   ├── README.md                              # Complete air-gap operator runbook (replaces 4-line stub)
│   ├── manifests/images.txt.example           # Includes Flux controllers + offline Headlamp Flux plugin image
│   └── scripts/{build-bundle,verify-signatures,import-to-private-registry}.sh
├── observability/                             # Cleanly separated declarative specs vs. Python provisioner runtime
│   ├── README.md                              # Boundary between charts/integrena-observability/ and observability/
│   ├── specs/{alerts/cell_alerts.json,dashboards/cell_360/,retention/stream_retention.json}
│   └── provisioner/{Dockerfile,src/obs_provisioner/}
├── scripts/                                   # ci/ (check_docs.py, render_charts.sh) + ops/ (diag_bundle.py with Flux CRD collectors)
├── docs/                                      # 100% industry-neutral cell-* naming
│   ├── architecture/                          # fluxcd-per-cell-gitops-architecture.md, cell-security-and-isolation.md, ...
│   └── sizing-and-cost/                       # cell-tiers-and-oci-cost-model.md
└── tests/                                     # 1:1 mirrored contract & unit test taxonomy
    ├── conftest.py & _helpers.py              # FLUX_DIR (replaces ARGOCD_DIR)
    ├── addons/                                # L3 catalog, Kyverno, cert-manager, ESO, Gateway API, Headlamp Flux plugin, Velero
    ├── airgap/                                # cosign save/load preservation & Mode B signed OCI config tests
    ├── charts/                                # Helm schema, template, pure helm.sh/hook & api-readyz-test contracts
    ├── gitops/                                # test_flux_contracts.py (replaces test_argocd_contracts.py)
    ├── observability/                         # cell_alerts (incl. 4 Flux alerts), cell_360 dashboards & stack contracts
    ├── ops/                                   # diag_bundle.py Flux CRD collector & scrubbing unit tests
    └── providers/                             # L1/L2 provider & Terragrunt contracts (incl. onprem 2-layer + gitops_bootstrap_info)
```

### 8.2 The 6 Repository Taxonomy Cleanups Folded Into V0
1. **Eliminate Dual Domain Naming (`utility_cell` → neutral `cell`):** Rename `utility_cell_alerts.json` → `cell_alerts.json`, `utility_cell_360/` → `cell_360/`, `utility-cell-security-and-isolation.md` → `cell-security-and-isolation.md`, and `utility-tiers-and-oci-cost-model.md` → `cell-tiers-and-oci-cost-model.md`.
2. **Enforce Strict 2-World Boundary (`providers/{aws,azure,gcp,oci}/` vs. `gitops/flux/data-services/`):** Restrict `providers/` strictly to cloud vendor OpenTofu modules (`aws`, `azure`, `gcp`, `oci`), decompose `providers/{azure,gcp}/` into SRP `.tf` files matching `aws`/`oci`, rename `argocd_bootstrap_info` → `gitops_bootstrap_info`, move Pure-Kubernetes stateful operators & CRs (OpenBao, CNPG, Strimzi, MinIO WORM) into `gitops/flux/data-services/{operators,clusters}/` (`prune: false`, zero Terraform required for Private DC / BYO-K8s), nest `gitops/flux/apps/integrena-cell/` for multi-app/SaaS modularity, and provide `terragrunt/examples/{aws-managed,aws-pure-k8s}/`.
3. **100% `addons/` ↔ `catalog.yaml` Parity:** Add missing `addons/security/external-secrets/` and `addons/networking/gateway-api/` hardened values, add `addons/security/cert-manager/values.yaml`, and standardize every add-on to `values.yaml` + optional `config/` for CRs.
4. **Decouple `observability/` Specs vs. Provisioner Runtime:** Separate declarative specs (`observability/specs/{alerts,dashboards,retention}/`) from container build & Python source (`observability/provisioner/{Dockerfile,src/}`) with a clear `observability/README.md`.
5. **Elevate `airgap-bundle/` to First-Class Air-Gap Delivery Tree:** Replace the 4-line stub `README.md` with a full operator runbook, organize into `scripts/` + `manifests/`, and upgrade `build-bundle.sh` / `import-to-private-registry.sh` to preserve Cosign signatures via `cosign save` / `cosign load` (Mode A & Mode B).
6. **1:1 Mirrored `tests/` Taxonomy:** Reorganize the flat 15 files under `tests/` into 1:1 mirrored packages (`tests/{addons,airgap,charts,gitops,observability,ops,providers}/`) matching every top-level `infra/` domain.

### 8.3 Complete File-by-File Change Impact Across `infra`

| Action | Path | Exact Change |
| :--- | :--- | :--- |
| **DONE** | `infra/.agents/AGENTS.md` & `infra/.agents/skills/infra-architect/SKILL.md` | Codified pure Helm decoupling, Flux CD v2 zero-trust invariants, Mode A/B air-gap, independent per-cell monitoring, and SaaS fleet extensibility |
| **DELETE** | `infra/gitops/argocd/*` | Remove all 7 Argo CD manifests/values files (zero dual GitOps stack) |
| **DELETE** | `infra/tests/test_argocd_contracts.py` | Replaced by `infra/tests/gitops/test_flux_contracts.py` |
| **CREATE** | `infra/gitops/flux/**` | Full Flux v2 manifests as specified in Section 8.1 |
| **CREATE** | `infra/tests/gitops/test_flux_contracts.py` | Automated contract tests enforcing every security, Cosign, RBAC, PSS, NetPol & drift-ignore invariant |
| **CREATE** | `infra/docs/architecture/fluxcd-per-cell-gitops-architecture.md` | Canonical committed version of this architecture & design spec |
| **CREATE** | `infra/addons/security/external-secrets/`, `infra/addons/networking/gateway-api/`, `infra/addons/security/cert-manager/values.yaml`, `infra/gitops/flux/data-services/`, `infra/terragrunt/examples/aws-pure-k8s/` | Close L3 `catalog.yaml` add-on parity gaps, add modular Pure-K8s Flux `data-services/` (`prune: false`), and document AWS Pure-K8s Terragrunt composition |
| **UPDATE** | `infra/charts/integrena-cell/` | Remove `migrations.useArgoPreSyncHook` from `values.yaml` / `values.schema.json` / `db-migrator-job.yaml`; remove all `argocd.argoproj.io/sync-wave` annotations; add Restricted-PSS `templates/tests/api-readyz-test.yaml` (`helm.sh/hook: test`); update `helm-unittest` assertions |
| **UPDATE** | `infra/charts/integrena-observability/` | Remove `provisioner.useArgoPostSyncHook` & `argocd.argoproj.io/*` annotations; add OTel Prometheus scrape target for `flux-system:8080/metrics`; update `helm-unittest` |
| **UPDATE** | `infra/addons/catalog.yaml`, `operations/headlamp/values.yaml`, `backup/velero/schedule-cell-dr.yaml` | Move `catalog.yaml` to `namespace: flux-system` with `flux: true`; add offline-baked Headlamp Flux plugin; switch Velero backup from `argocd` to `flux-system`; standardize add-on `config/` subfolders |
| **UPDATE** | `infra/providers/{aws,azure,gcp,oci}/` | Restrict `providers/` strictly to cloud vendors (delete Terraform-wrapped `onprem`/`kubernetes` provider); decompose `azure`/`gcp` into SRP `.tf` files; rename `argocd_bootstrap_info` → `gitops_bootstrap_info` |
| **UPDATE** | `infra/observability/` | Restructure into `specs/{alerts/cell_alerts.json,dashboards/cell_360/,retention/}` + `provisioner/{Dockerfile,src/}` + `README.md`; add the 4 proactive Flux alerts; update `release-please-config.json` & `release-provisioner-image.yml` paths |
| **UPDATE** | `infra/airgap-bundle/` | Organize into `scripts/` + `manifests/images.txt.example` + complete `README.md`; use `cosign save` / `cosign load` (preserving KMS signatures & digests intact, replacing unsigned `helm push *.tgz`); include Flux controllers + Headlamp Flux plugin + Mode B OCI config bundle |
| **UPDATE** | `infra/scripts/ops/_collectors.py` & `diag_bundle.py` | Collect Flux v2 CRDs (`HelmRelease`, `Kustomization`, `OCIRepository`, `GitRepository`) and emit typed Flux findings |
| **UPDATE** | `infra/tests/**` | Mirror 1:1 into `tests/{addons,airgap,charts,gitops,observability,ops,providers}/`; replace `ARGOCD_DIR` with `FLUX_DIR`; update all contract tests for Flux, on-prem 2-layer, `gitops_bootstrap_info`, neutral `cell_*` names, and `cosign save`/`load` |
| **UPDATE** | `infra/docs/` | Rename `utility-cell-security-and-isolation.md` → `cell-security-and-isolation.md` and `utility-tiers-and-oci-cost-model.md` → `cell-tiers-and-oci-cost-model.md`; update all L3/L5/L6 GitOps diagrams and tables from Argo CD to Flux CD |
| **UPDATE** | `infra/.github/workflows/ci-infra.yml` & `release-chart.yml` | Add `kubeconform -strict` Flux v2 CRD schema validation in `ci-infra.yml`; ensure `release-chart.yml` Cosign-signs every published OCI Helm chart with KMS key |

---

## 9. Mandatory Verification & Automated Contract Test Matrix

No manual trust—every architectural guardrail is locked down by CI in `infra/tests/test_flux_contracts.py` and `infra/.github/workflows/ci-infra.yml`:

| Gate | Tool / Test | Enforced Invariant |
| :--- | :--- | :--- |
| **1. Schema Validation** | `kubeconform -strict` (with Flux CRD schemas) | Every Flux `OCIRepository`, `HelmRelease`, `Kustomization`, `Alert`, `Provider` validates strictly against upstream Flux v2 OpenAPI schemas |
| **2. Zero Legacy Argo Leakage** | `test_flux_contracts.py::test_zero_argocd_references_in_charts_and_addons` | Fails CI if any `argocd.argoproj.io/`, `useArgoPreSyncHook`, `useArgoPostSyncHook`, or `gitops/argocd` remains anywhere in `charts/`, `addons/`, or `gitops/` |
| **3. Offline Cosign & Helm Layer Mandate** | `test_flux_contracts.py::test_prod_oci_sources_require_offline_cosign_and_layer_selector` | Every production `OCIRepository` MUST define `spec.verify.provider == "cosign"` with `secretRef` (omitting `matchOIDCIdentity`), pin `ref.digest` (no `ref.semver` in Prod), and set `layerSelector` (`application/vnd.cncf.helm.chart.content.v1.tar+gzip`, `operation: copy`) for Helm chart sources |
| **4. Least-Privilege, Zero Cross-NS Refs & L5 CRD Skip** | `test_flux_contracts.py::test_flux_controllers_enforce_no_cross_ns_scoped_sa_and_l5_crd_skip` | `flux-instance-values.yaml` MUST set `--no-cross-namespace-refs=true`; every `HelmRelease` & `Kustomization` MUST declare an explicit non-default `serviceAccountName` with zero cross-namespace `dependsOn`; L5 `HelmRelease`s MUST set `crds: Skip`; `flux-cell-reconciler` MUST have zero `ClusterRoleBinding` |
| **5. Restricted PSS & Zero-Trust NetPol** | `test_flux_contracts.py::test_flux_controllers_enforce_restricted_pss_and_netpol` | All Flux controllers enforce `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `runAsNonRoot: true`, plus default-deny `NetworkPolicy` explicitly permitting intra-NS `source:9090` and `notification:9090` |
| **6. Prod Automation Lockout** | `test_flux_contracts.py::test_prod_overlay_forbids_image_automation_controllers` | Production `flux-instance-values.yaml` and `apps/overlays/prod/` MUST NOT enable `image-reflector-controller` or `image-automation-controller` |
| **7. Native Helm Rollback, Real Smoke Test & Drift Ignores** | `test_flux_contracts.py::test_cell_helmrelease_enforces_rollback_smoke_test_and_hpa_ignores` | `integrena-cell` `HelmRelease` MUST enable `upgrade.remediation.strategy: rollback`, `remediateLastFailure: true`, `test.enable: true`, `charts/integrena-cell/templates/tests/api-readyz-test.yaml` MUST exist with `helm.sh/hook: test`, and `driftDetection.ignore` MUST cover `/spec/replicas` on `api`, `stream-worker`, and `critical-worker` |
| **8. Air-Gap Cosign Preservation** | `test_airgap_contracts.py` | `build-bundle.sh` and `import-to-private-registry.sh` MUST preserve OCI Cosign signatures via `cosign save` / `cosign load` (forbidding raw unsigned `helm push *.tgz` re-packaging) and bundle Flux + Headlamp Flux plugin images |
| **9. Helm Unit & Template Gates** | `helm lint` + `helm unittest` + Trivy K8s misconfig | Both `charts/integrena-cell` and `charts/integrena-observability` render cleanly with pure `helm.sh/hook` annotations and zero HIGH/CRITICAL Trivy K8s findings |
| **10. Repo Taxonomy & Neutrality Gate** | `tests/{addons,gitops,providers,observability}/` | Enforces 100% `addons/catalog.yaml` directory parity, strict 2-World boundary (4 cloud providers + Flux `data-services/` with `prune: false`), `gitops_bootstrap_info` outputs, zero `utility_cell_*` leakage, and 1:1 mirrored `tests/` taxonomy |
| **11. Local `kind` End-to-End Dry Run** | Local `kind-integrena-local` cluster verification | Bootstrap Flux into `kind`, reconcile `integrena-observability` + `integrena-cell` via `HelmRelease`, verify `helm test`, Headlamp Flux plugin visibility, OTel scrape metrics in OpenObserve, and `diag_bundle.py` Flux output |

---

## 10. Phased Implementation Plan

1. **Phase 1 — Pure Helm Chart Decoupling (`charts/`):** Strip `useArgoPreSyncHook`, `useArgoPostSyncHook`, and all `argocd.argoproj.io/*` annotations from `charts/integrena-cell` and `charts/integrena-observability`; add Restricted-PSS `templates/tests/api-readyz-test.yaml`; add Flux OTel scrape config; update `helm-unittest` suites.
2. **Phase 2 — Hardened `infra/gitops/flux/` & Deletion of `infra/gitops/argocd/`:** Author the Flux install values (standard + OpenShift SCC overlay), zero-trust `flux-system` NetworkPolicy (including `source:9090` & `notification:9090`), scoped RBAC reconcilers, same-namespace `flux-system` `Kustomization` DAG, L3 add-on releases, L5 `HelmRelease` (`crds: Skip`, rollback remediation, real `helm test`, HPA/KEDA drift ignore, `configMapGenerator`) + `dev`/`qa`/`prod` overlays (with offline Cosign `layerSelector` + digest pinning), and `notification-controller` alerts.
3. **Phase 3 — Operations, Monitoring, Providers, Air-Gap & Taxonomy Alignment:** Complete `addons/` parity (`external-secrets`, `gateway-api`, `cert-manager/values.yaml`, Headlamp offline Flux plugin, Velero `flux-system`), restrict `providers/` strictly to cloud vendors (`aws`, `azure`, `gcp`, `oci`) + `terragrunt/examples/{aws-managed,aws-pure-k8s}/`, move Pure-Kubernetes L2 stateful operators & CRs into `gitops/flux/data-services/{operators,clusters}/` (`prune: false`), nest `gitops/flux/apps/integrena-cell/` for multi-app/SaaS modularity, decompose `azure`/`gcp` `.tf` files, rename `argocd_bootstrap_info` → `gitops_bootstrap_info`, restructure `observability/` into `specs/` + `provisioner/` with neutral `cell_alerts.json` (incl. 4 Flux alerts) + `cell_360/`, upgrade `airgap-bundle/` to `cosign save`/`load` (Mode A & Mode B) with complete `README.md`, and update `scripts/ops/diag_bundle.py` for Flux CRDs.
4. **Phase 4 — 1:1 Mirrored Contract Tests, CI & Neutral Architecture Docs:** Reorganize `tests/` into 1:1 mirrored subdirectories (`tests/{addons,airgap,charts,gitops,observability,ops,providers}/`), implement `tests/gitops/test_flux_contracts.py`, add Flux CRD `kubeconform -strict` validation in `infra/.github/workflows/ci-infra.yml` + OCI chart Cosign signing in `release-chart.yml`, neutralize `docs/` filenames, and run the full `infra` verification suite (`pytest`, `helm lint`, `helm unittest`, `kubeconform`, `ruff`, `mypy`, `check_docs.py`).
5. **Phase 5 — Local `kind` Live Verification:** Replace Argo CD with Flux in `kind-integrena-local`, verify `helm test`, Headlamp Flux plugin + OpenObserve Flux metrics + `HelmRelease` rollback behavior end-to-end.
