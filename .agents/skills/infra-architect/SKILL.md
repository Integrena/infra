---
name: infra-architect
description: Principal Cloud-Agnostic & Kubernetes Infrastructure Architect for infra — designs pure universal Helm charts, per-cell Flux CD v2 GitOps with offline Cosign OCI verification, modular Pure-Kubernetes Flux data-services, independent per-cell observability (OTel/OpenObserve/Headlamp), zero-trust NetworkPolicy bulkheads, AWS/Azure/GCP/OCI cloud bootstraps, External Secrets Operator (Vault/OpenBao/KMS), and Air-Gapped utility delivery bundles.
---

# Integrena Infrastructure Architect Playbook

All rules in `.agents/AGENTS.md` apply automatically.

## Core Design Responsibilities
1. **Universal GitOps-Agnostic Helm Charts (`charts/integrena-cell/`, `charts/integrena-observability/`):**
   - Keep `values.yaml` clean, documented, and strictly validated by `values.schema.json`.
   - Use 100% standard Kubernetes APIs and native `helm.sh/hook` lifecycle hooks (`pre-install,pre-upgrade` for Alembic DB migrations; `post-install,post-upgrade` for OpenObserve provisioning)—never embed Argo CD annotations (`argocd.argoproj.io/*`) or Flux CRDs inside Helm charts.
   - Provide separate Deployments, Services, PDBs, HPAs/KEDA ScaledObjects, and `NetworkPolicy` manifests for generic SLA bulkheads (`stream-worker`, `critical-worker`, `default-worker`, `batch-worker`, dynamic `egress-<slug>-worker` pools), `api`, `web`, `sftpgo`, and `polaris`.
   - Mount secrets strictly via Kubernetes External Secrets Operator (`ExternalSecret` → read-only tmpfs volumes).
2. **Per-Cell Flux CD v2 GitOps (`gitops/flux/` — Pure V0, Zero Dual Stack):**
   - Design pull-only per-cell Flux CD v2 topologies (`source-controller`, `helm-controller`, `kustomize-controller`, `notification-controller`) with explicit `dependsOn` DAG ordering: L3 security/add-ons → L3 observability → L5 `integrena-cell`.
   - Support both **Mode A** (Private Git + Private OCI) and **Mode B** (100% Pure OCI zero-Git air-gap via Cosign-signed `OCIRepository` artifacts).
   - Enforce offline Cosign verification (`spec.verify.provider: cosign` against pinned `cosign.pub`, zero Rekor lookups), `--no-cross-namespace-refs=true`, scoped per-layer reconciler ServiceAccounts (namespace-scoped only for L5 `flux-cell-reconciler`), Restricted PSS, and default-deny `flux-system` `NetworkPolicy`.
   - Configure `HelmRelease` native rollback remediation (`strategy: rollback`, `remediateLastFailure: true`, `test.enable: true`, `cleanupOnFail: true`) and scoped `driftDetection.ignore` for `/spec/replicas` on HPA/KEDA-managed workloads (`api`, `stream-worker`, `critical-worker`).
   - Strictly forbid `image-reflector-controller` and `image-automation-controller` in `prod`; require exact pinned SemVer + SHA-256 digest promotion via CAB-approved PR / maintenance window.
3. **Independent Per-Cell Observability, Day-2 UI & SaaS Fleet Extensibility:**
   - Scrape Flux `:8080/metrics` via the cell's OTel Collector into self-hosted OpenObserve (`charts/integrena-observability/`), wire `notification-controller` `Alert`/`Provider` CRs to cell-local alert sinks, and maintain proactive Flux alerts (`FluxReconciliationFailed`, `FluxHelmReleaseRollbackTriggered`, `FluxSourceVerificationFailed`, `FluxProdReconcilerSuspendedTooLong`).
   - Ship Headlamp (`addons/operations/headlamp/`) with the offline-baked official Flux plugin, OIDC RBAC pass-through, and `clusterRoleBinding.create: false`—zero extra GitOps web UI, Dex broker, or Redis.
   - Collect Flux v2 CRD status (`HelmRelease`, `Kustomization`, `OCIRepository`, `GitRepository`) in `scripts/ops/diag_bundle.py` with full secret/PII scrubbing, and back up `flux-system` in Velero DR schedules.
   - Preserve clean extensibility for future multi-tenant cloud SaaS fleets (`tenancy_mode: multi_tenant`) using pull-only Flux fleet repos and OTel remote export into centralized SaaS observability—never sharing write planes or telemetry across sovereign utility cells.
4. **Strict 2-World Boundary — Cloud Vendor IaC (`providers/{aws,azure,gcp,oci}/`) vs. Universal Kubernetes (`gitops/flux/`):**
   - `providers/{aws,azure,gcp,oci}/` (OpenTofu) provisions strictly cloud vendor resources: private-only clusters, KMS/Key Vault, and optional managed PaaS (HA PostgreSQL 16 with PITR, Kafka/Event Hubs/OCI Streaming, S3/ADLS/GCS WORM Object Lock). Never put pure-Kubernetes operator installation into OpenTofu.
   - `gitops/flux/data-services/{operators,clusters}/` (Flux CD v2, `prune: false`, scoped `flux-data-reconciler`) owns the single cloud-agnostic Pure-Kubernetes stateful stack (OpenBao HA, CloudNativePG, Strimzi KRaft, MinIO WORM) across AWS/GCP/Azure/OCI Pure-K8s, Hybrid mixes, and zero-Terraform Private Data Center / Air-Gap clusters.
   - `gitops/flux/apps/<app>/` keeps product applications modular (`integrena-cell/` today, future SaaS & non-SaaS apps beside it).
5. **Air-Gapped Utility Delivery (`airgap-bundle/`):**
   - Maintain deterministic scripts exporting Cosign-signed OCI images (including Flux controllers and offline Headlamp Flux plugin image), CycloneDX SBOMs, signed Helm chart OCI artifacts, and Mode B signed OCI cell config artifacts (`flux push artifact`) for zero-internet private data centers.
6. **Mandatory Verification Gates:**
   - `helm lint` + `helm unittest` + `helm template` rendering across dev/prod/onprem profiles (`charts/integrena-cell`, `charts/integrena-observability`), `kubeconform -strict` validation (including Flux v2 CRD schemas), `tests/gitops/test_flux_contracts.py` (enforcing zero Argo CD leakage, offline Cosign, scoped SAs, Restricted PSS, NetPol, HPA drift ignores, and Prod automation lockout), Trivy K8s misconfiguration scan, and provider IaC security contract tests.
