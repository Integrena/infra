# L3 Cluster Add-Ons (`addons/`, Grouped by Functionality)

All cluster-scoped controllers, admission policies, and DR schedules live strictly in this directory — **never inside `charts/integrena-cell/`**. This preserves the RBAC boundary between:

- **L3 Cluster Add-Ons (Cluster-Admin / Utility IT Approved, reconciled via `flux-addons-reconciler`):** `addons/{security,networking,autoscaling,backup,operations}/`
- **L5 Cell Workloads (`charts/integrena-cell/`, reconciled via namespace-scoped `flux-cell-reconciler`):** Strictly namespace-scoped, standard Kubernetes APIs only.

## Functional Directory Layout (100% Parity with `catalog.yaml`)

| Path | Function |
| :--- | :--- |
| `catalog.yaml` | Declarative T1–T4 enablement matrix in `namespace: flux-system` (`flux: true` across all tiers) |
| `security/kyverno/` | `values.yaml`, offline Cosign `verify-signed-images.yaml` (zero Rekor), and `enforce-restricted-pss.yaml` |
| `security/cert-manager/` | `values.yaml` + air-gap-native `cluster-issuers.yaml` (OpenBao/Vault PKI & Cell Private CA) |
| `security/external-secrets/` | Hardened Restricted-PSS `values.yaml` for External Secrets Operator |
| `security/trivy-operator/` | Continuous in-cluster CVE & CIS scanner `values.yaml` (Restricted PSS + offline CVE DB mirror) |
| `networking/gateway-api/` | Hardened Restricted-PSS `values.yaml` for Kubernetes Gateway API controller (Envoy Gateway default) |
| `autoscaling/keda/` | Hardened Restricted-PSS `values.yaml` for Kafka lag & queue autoscaling |
| `backup/velero/` | `values.yaml` & `schedule-cell-dr.yaml` backing up `integrena-prod`, `observability`, `flux-system`, `cert-manager` (excludes PITR/Kafka volumes) |
| `operations/headlamp/` | CNCF Headlamp Day-2 UI with offline-baked official Flux plugin (`@headlamp-k8s/flux`), ESO-managed OIDC RBAC pass-through, and zero `cluster-admin` |
