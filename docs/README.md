# Integrena Infrastructure Documentation

Single source of truth for **Cloud Infrastructure**, **Kubernetes & Helm Operations**, **Security & Network Bulkheads**, **Sizing & Cost Models**, and **Observability Runbooks**.

> **Application, Domain, Strategy & Energy Solution Docs** live in the sibling repository: **[`Integrena/integrena/docs/`](https://github.com/Integrena/integrena/tree/development/docs)**.

---

## Documentation Map

| Document | Purpose |
|---|---|
| [`architecture/cell-security-and-isolation.md`](./architecture/cell-security-and-isolation.md) | Single-Tenant Cell K8s/Helm design, NERC CIP network/encryption/DR, OTel observability & security boundaries |
| [`architecture/fluxcd-per-cell-gitops-architecture.md`](./architecture/fluxcd-per-cell-gitops-architecture.md) | Canonical ADR-014 Flux CD v2 per-cell GitOps, Mode A/B air-gap Cosign OCI delivery, zero-trust RBAC/NetPol, Headlamp Flux UI, and SaaS fleet extensibility |
| [`architecture/cloud-agnostic-and-onprem-deployment.md`](./architecture/cloud-agnostic-and-onprem-deployment.md) | Zero-cloud-lock-in Open Wire Protocol stack (EKS/AKS/GKE/OKE/OpenShift/RKE2), S3/MinIO, Polaris, SFTPGo, ESO/Vault, Keycloak & Air-Gapped deployment |
| [`architecture/infrastructure-lifecycle-and-delivery-taxonomy.md`](./architecture/infrastructure-lifecycle-and-delivery-taxonomy.md) | 6-layer infrastructure lifecycle & blast-radius separation, Single-Tenant Sovereignty (Rancher+RKE2 vs. KubeSphere), zero-log-scrolling SRE diagnostics (`<5 min` MTTD), and DevOps roadmap |
| [`architecture/cicd-standard.md`](./architecture/cicd-standard.md) | Organization-wide CI/CD standard governing all 4 Integrena repositories (change gating, SLSA supply chain, toolchains, quota safety) |
| [`architecture/cicd-architecture.md`](./architecture/cicd-architecture.md) | `Integrena/infra` CI/CD workflow DAG, path filters, 3-stage chart & provisioner releases, and security audits |
| [`sizing-and-cost/cell-tiers-and-oci-cost-model.md`](./sizing-and-cost/cell-tiers-and-oci-cost-model.md) | Cell T-shirt sizing tiers, compute/storage profiles, and OCI cost model |

## Related Platform & Chart Sources
- Application Utility Cell chart: [`../charts/integrena-cell/`](../charts/integrena-cell/)
- Observability Platform chart: [`../charts/integrena-observability/`](../charts/integrena-observability/)
- Observability-as-Code (dashboards, alerts, retention): [`../observability/`](../observability/)
- Cloud provider bootstraps: [`../providers/`](../providers/)
- Air-gapped delivery bundle scripts: [`../airgap-bundle/`](../airgap-bundle/)
