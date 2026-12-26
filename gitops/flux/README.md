# Flux CD v2 — Universal Per-Cell & Multi-App Kubernetes Platform (`gitops/flux/`)

`gitops/flux/` is **World 2 — 100% of Everything Inside Kubernetes** (sole canonical GitOps engine; zero Argo CD dual stack). It runs identically across **all 9 deployment modes** (AWS/GCP/Azure/OCI Managed, AWS/GCP/Azure/OCI Pure-K8s, and Private Data Center Air-Gap) as well as Hybrid mixes and future multi-tenant SaaS apps.

## Directory Layout

- `install/` — Hardened `flux2` Helm values ([flux-instance-values.yaml](install/flux-instance-values.yaml)), OpenShift Restricted-v2 SCC patch ([flux-openshift-scc-patch.yaml](install/flux-openshift-scc-patch.yaml)), zero-trust [network-policy-flux-system.yaml](install/network-policy-flux-system.yaml), and least-privilege per-layer [rbac-reconcilers.yaml](install/rbac-reconcilers.yaml) (`flux-addons-reconciler`, `flux-data-reconciler`, `flux-observability-reconciler`, and strictly namespace-scoped `flux-cell-reconciler`).
- `clusters/cell-template/` — Same-namespace `flux-system` reconciliation DAG (`kustomizations-dag.yaml`, 100% compatible with `--no-cross-namespace-refs=true` and Mode B pure-OCI zero-Git air-gap).
- `infrastructure/` — **L3 Base Platform (Always ON):** Cert-Manager, External Secrets Operator (sole owner across all 9 deployment modes), Kyverno, Gateway API, Headlamp (offline Flux plugin), Velero.
- `data-services/` — **L2 Pure-Kubernetes Stateful Stack (Optional Modular Switches, `prune: false`):**
  - `operators/` — Restricted-PSS `integrena-platform` namespace, Cosign-verified `OCIRepository` sources, and operator `HelmRelease`s (`openbao`, `cloudnative-pg`, `strimzi-kafka-operator`, `minio-operator`).
  - `clusters/{openbao,postgres,kafka,object-store}/` — 4 independent stateful CR switches (`ClusterSecretStore`, CNPG `Cluster` + PgBouncer `Pooler`, Strimzi KRaft `Kafka` + 6 canonical topics, MinIO WORM `Tenant`). Enable all 4 for Pure-K8s / Air-Gap, cherry-pick for Hybrid, or omit for Cloud Managed RDS/MSK/S3.
  - `profiles/t0-starter/{operators,clusters}/` — Lean `< 100K`-meter T0 starter overlay (`prune: false`): OpenBao + 1-node CNPG with ESO-backed Barman S3 WAL PITR (`RPO < 5m`), stripping Strimzi Kafka, MinIO, and PgBouncer Pooler.
- `observability/` — **L4 Independent Per-Cell Monitoring:** Cosign-verified `integrena-observability` `HelmRelease` (OpenObserve + OTel Collector scraping `flux-system:8080/metrics`).
- `apps/` — **L5 Product Applications (Modular — Ready for Multi-App & SaaS):**
  - `integrena-cell/{base,overlays/{dev,qa,prod}}/` — Single-customer Cell `HelmRelease` with `crds: Skip`, automatic `helm rollback`, real `helm test` (`api-readyz-test`), HPA/KEDA `/spec/replicas` drift ignore, and offline Cosign digest pinning in `prod`.
  - Future SaaS & non-SaaS apps (`integrena-saas/`, `integrena-agents/`, etc.) drop cleanly beside `integrena-cell/`.
- `notifications/` — Flux `notification-controller` webhook routing to cell-local OpenObserve / Alertmanager.

## Bootstrap Quickstart (Private Data Center / Air-Gapped / BYO-K8s — Zero Terraform)

```bash
kubectl create ns flux-system
kubectl label ns flux-system \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted --overwrite
helm upgrade --install flux2 oci://registry.internal.cell.local/integrena/charts/flux2 \
  --version 2.15.0 -n flux-system -f gitops/flux/install/flux-instance-values.yaml --wait
kubectl apply -f gitops/flux/install/rbac-reconcilers.yaml \
  -f gitops/flux/install/network-policy-flux-system.yaml
```
- **OpenShift Restricted-v2 SCC:** Apply `gitops/flux/install/flux-openshift-scc-patch.yaml` via Kustomize or Helm `--post-renderer` to clear `fsGroup: 1337`.
