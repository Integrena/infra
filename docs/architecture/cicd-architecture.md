# `Integrena/infra` — CI/CD Architecture

> **Repository:** `Integrena/infra` (Universal Helm Charts, Multi-Cloud/On-Prem OpenTofu Bootstraps, Observability Provisioner, Air-Gap Bundles, GitOps Manifests)  
> **Governing Standard:** [Integrena Enterprise CI/CD Standard](./cicd-standard.md)  
> **Single Required Branch-Protection Gate:** `Infra Quality Gates`

---

## 1. Workflow Inventory

| Workflow | Trigger | Purpose | Required Gate |
|---|---|---|---|
| `.github/workflows/ci-infra.yml` | `pull_request`, `push` (`development`, `main`), `workflow_dispatch` | Change-gated Helm, per-provider OpenTofu `1.10.0`, Provisioner Docker + Trivy, GitOps/Contract tests (`uv`), Docs, `actionlint` & Secret scan | `Infra Quality Gates` |
| `.github/workflows/release-chart.yml` | `push` tags `chart-v*` / `cell-chart-v*` / `obs-chart-v*`, `workflow_dispatch` (`main`/`development`, optional `chart`) | 3-stage zero-trust Helm chart verify/package -> immutable GHCR push -> Cosign OIDC sign & verify | Verifies passing `Infra Quality Gates` on target SHA |
| `.github/workflows/release-provisioner-image.yml` | `push` tags `obs-v*`, `workflow_dispatch` (`main`/`development`) | 3-stage zero-trust provisioner image build/scan -> immutable GHCR push with provenance + SBOM -> Cosign OIDC sign & verify | Verifies passing `Infra Quality Gates` on target SHA |
| `.github/workflows/security-audit.yml` | Weekly Sunday 02:00 UTC, `workflow_dispatch` | Proactive Trivy audit across rendered Helm manifests, all 5 OpenTofu providers, filesystem/secrets, and provisioner OCI image | Scheduled audit |
| `.github/dependabot.yml` | Weekly (grouped, max 5 open PRs) | Automated SHA-pinned GitHub Actions, Python CI pins, Docker, and Terraform provider updates targeting `development` | Standard PR CI |

---

## 2. Target Topology (`ci-infra.yml`)

```mermaid
flowchart LR
    Event["PR / Push (dev, main)"] --> Changes["changes (5m, pull-requests:read)"]
    Changes -->|"workflows"| AL["actionlint (5m)"]
    Changes -->|"docs"| Docs["docs-check (5m)"]
    Changes -->|"any PR or push"| Secret["secret-scan via Trivy fs (5m)"]
    Changes -->|"helm"| Helm["helm-lint: lint, unittest, kubeconform, Trivy (10m)"]
    Changes -->|"provider_matrix != []"| Tofu["opentofu-validate 1.10.0 dynamic matrix (10m)"]
    Changes -->|"observability"| ProvImg["provisioner-docker-scan: build + Trivy CRITICAL (10m)"]
    Changes -->|"contracts"| Contracts["gitops-and-contracts: ArgoCD, CRs, ShellCheck, uv pytest/mypy/ruff (10m)"]

    Changes --> Gate["Infra Quality Gates (5m, always)"]
    AL --> Gate
    Docs --> Gate
    Secret --> Gate
    Helm --> Gate
    Tofu --> Gate
    ProvImg --> Gate
    Contracts --> Gate
```

---

## 3. Path-Filter Matrix (`ci-infra.yml`)

| Filter Output | Triggering Paths | Jobs Enabled |
|---|---|---|
| `ci_config` | `.github/workflows/ci-infra.yml`, `.github/actions/**`, `scripts/ci/**`, `pyproject.toml`, `uv.lock` | Forces ALL jobs `true` (all 5 providers) + `actionlint` |
| `workflows` | `.github/workflows/**`, `.github/actions/**` | `actionlint` |
| `docs` | `docs/**`, `*.md`, `**/README.md` | `docs-check` |
| `charts` | `charts/**` | `helm-lint`, `gitops-and-contracts` |
| `observability` | `observability/**` | `provisioner-docker-scan`, `gitops-and-contracts` |
| `provider_{aws,azure,gcp,oci,onprem}` | `providers/<provider>/**` | Adds `<provider>` to `provider_matrix`, enables `gitops-and-contracts` |
| `gitops_airgap` | `gitops/**`, `airgap-bundle/**`, `tests/**`, `scripts/**`, `pyproject.toml`, `uv.lock` | `gitops-and-contracts` |

---

## 4. Repo-Local Composite Actions

| Path | Responsibility |
|---|---|
| `.github/actions/setup-helm-tools/action.yml` | Single source of truth for pinned Helm `v3.17.0`, `helm-unittest v0.7.1`, and `kubeconform v0.6.7` |
| `.github/actions/install-kubeconform/action.yml` | Inline SHA-256-verified `kubeconform v0.6.7` installer shared by `setup-helm-tools` and `gitops-and-contracts` |
| `.github/actions/actionlint/action.yml` | Inline SHA-256-verified `actionlint v1.7.12` workflow validator |
| `.github/actions/docs-check/action.yml` | Runs `scripts/ci/check_docs.py` (tested by `tests/test_check_docs.py`) |
