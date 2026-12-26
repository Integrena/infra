# Cell Observability Specs & OpenObserve Provisioner (`observability/`)

Clean separation between **declarative observability specs** and the **zero-dependency OpenObserve provisioner container image**:

- `specs/alerts/cell_alerts.json` — Proactive PromQL alerts-as-code (including 4 Flux CD v2 GitOps alerts: `FluxReconciliationFailed`, `FluxHelmReleaseRollbackTriggered`, `FluxSourceVerificationFailed`, `FluxProdReconcilerSuspendedTooLong`).
- `specs/dashboards/cell_360/` — Modular 8-tab OpenObserve v8 360° Cell Forensics dashboard bundle.
- `specs/retention/stream_retention.json` — Per-stream retention policies (`k8s_events`, metrics, logs, traces).
- `provisioner/` — Container build (`Dockerfile`) and zero-dependency Python 3.13 provisioner (`python3 -m observability.provisioner.provision_all`) executed as a native Helm `post-install,post-upgrade` Job by `charts/integrena-observability/`.

*Note:* Kubernetes deployment manifests (OpenObserve HA, OTel Collector scraping Flux `:8080/metrics`, kube-state-metrics, OAuth2 Proxy) live strictly in `charts/integrena-observability/`.
