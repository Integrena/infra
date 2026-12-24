# L3 Cluster Add-Ons (`addons/`, Grouped by Functionality)

All cluster-scoped controllers, admission policies, and DR schedules live strictly in this directory — **never inside `charts/integrena-cell/`**. This preserves the RBAC boundary between:

- **L3 Cluster Add-Ons (Cluster-Admin / Utility IT Approved):** `addons/{security,autoscaling,backup,operations}/`
- **L5 Cell Workloads (`charts/integrena-cell/`):** Strictly namespace-scoped, standard Kubernetes APIs only.

## Functional Directory Layout

| Path | Function |
| :--- | :--- |
| `catalog.yaml` | Declarative T1–T4 enablement matrix consumed by per-utility Argo CD `ApplicationSet` |
| `security/kyverno/verify-signed-images.yaml` | Offline-native Cosign public-key verification (zero outbound Rekor calls) |
| `security/kyverno/enforce-restricted-pss.yaml` | NERC-CIP Restricted Pod Security Standards & immutable tag enforcement across all container types |
| `security/cert-manager/cluster-issuers.yaml` | Air-gap-native `ClusterIssuer` templates (OpenBao/Vault PKI & Utility Private CA) + Ops Cockpit TLS `Certificate` |
| `security/trivy-operator/values.yaml` | Continuous in-cluster CVE & CIS scanner configured for Restricted PSS and offline CVE DB mirrors |
| `autoscaling/keda/values.yaml` | Hardened Restricted-PSS Helm values for Kafka lag & queue autoscaling |
| `backup/velero/values.yaml` & `schedule-cell-dr.yaml` | Scheduled Kubernetes object & non-DB PVC DR backup to local S3-compatible storage (excludes live Postgres/Kafka volumes backed by PITR/replication) |
| `operations/headlamp/values.yaml` | CNCF Headlamp Day-2 Kubernetes & Trivy cluster explorer with Restricted PSS, ESO-managed OIDC RBAC pass-through, and zero shared cluster-admin ServiceAccount |
