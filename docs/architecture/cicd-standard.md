# Integrena Enterprise CI/CD Standard

> **Scope:** All 4 private GitHub repositories (`Integrena/integrena`, `Integrena/infra`, `Integrena/website`, `Integrena/utility-reference-sandbox`)  
> **Companion Repo Specs (1 per Repository):**
> - [`Integrena/integrena` CI/CD Architecture](https://github.com/Integrena/integrena/blob/development/docs/architecture/cicd-architecture.md)
> - [`Integrena/infra` CI/CD Architecture](./cicd-architecture.md)
> - [`Integrena/website` CI/CD Architecture](https://github.com/Integrena/website/blob/development/docs/architecture/cicd-architecture.md)
> - [`Integrena/utility-reference-sandbox` CI/CD Architecture](https://github.com/Integrena/utility-reference-sandbox/blob/development/docs/architecture/cicd-architecture.md)

---

## 1. Documentation Ownership Model

This standard defines **organization-wide CI/CD invariants once** (single source of truth). Each repository maintains its own dedicated CI/CD architecture specification describing its exact job DAG, path filters, release/CD pipelines, and branch-protection checks without duplicating the shared rules below.

---

## 2. Core Topology

```mermaid
flowchart LR
    Event["PR or Push (development, main)"] --> Changes["changes job (dorny/paths-filter)"]
    Changes -->|"workflow or action edit"| All["Force ALL suites + actionlint"]
    Changes -->|"docs or markdown"| Docs["docs-check (links + hygiene)"]
    Changes -->|"secret hygiene"| Sec["secret-scan via Trivy fs"]
    Changes -->|"domain paths"| Suites["Repo-Specific Build, Test & Security Suites"]
    All --> Gate["Single Required Aggregator Gate"]
    Docs --> Gate
    Sec --> Gate
    Suites --> Gate
    Gate -->|"Protected Merge"| Branch["development / main"]
    Branch -->|"SemVer Tag or Push"| Release["Zero-Trust Multi-Stage Release / CD"]
```

---

## 3. Non-Negotiable Architecture Pillars

### Pillar 1 — Change-Based Job Gating (Never Workflow-Level `paths` / `paths-ignore`)
1. **No workflow-level `paths:` or `paths-ignore:`** on any workflow backing a required branch-protection check.
2. **Mandatory `changes` job contract (`dorny/paths-filter`):**
   - Declares explicit job permissions `contents: read` and `pull-requests: read` (required on private repositories).
   - On `push` (`development`, `main`) or `workflow_dispatch`, forces all verification suites to `true`.
   - **Self-Edit Fail-Safe:** Editing a CI workflow or `.github/actions/**` forces all repo suites plus `actionlint` to run.
3. **Fail-Safe Dynamic Matrix Guard:** Every `fromJSON(...)` matrix job guards against empty `[]` arrays with an explicit job-level `if:` condition.

### Pillar 2 — Single Always-Present Required Aggregator Gate

| Repository | Required Status Check Name |
|---|---|
| `Integrena/integrena` | `quality-gates` |
| `Integrena/infra` | `Infra Quality Gates` |
| `Integrena/website` | `Website Quality Gate` |
| `Integrena/utility-reference-sandbox` | `verify` |

**Aggregator Contract (`if: always()`):** `changes` and `secret-scan` MUST be `success`; every conditional job MUST be `success` or `skipped` (`failure` or `cancelled` always fails the gate).

### Pillar 3 — Supply-Chain Integrity (SLSA Level 2/3 Discipline)
1. **Immutable 40-Character Commit-SHA Pinning:** Every third-party `uses:` across both `.github/workflows/*.yml` and `.github/actions/*/action.yml` is pinned to a verified 40-character commit SHA with an inline version comment (`# vX.Y.Z`).
2. **External Binary & Schema Pinning:** External binaries (`kubeconform`, `actionlint`) verify inline SHA-256 digests; `datreeio/CRDs-catalog` is pinned to an immutable commit SHA (`949aa8790a8382b195262b7b0655f7c91989fb62`).
3. **Least-Privilege `permissions:`:** Default `permissions: { contents: read }` at workflow level; `packages: write` and `id-token: write` are scoped solely to Stage-2 publish jobs.
4. **Zero-Trust 3-Stage Release Pattern (All OCI Images & Helm Charts):**
   - **Stage 0 (`validate-release`):** Validate strict SemVer tag or `main`/`development` dispatch and confirm passing required CI aggregator on `github.sha`.
   - **Stage 1 (read-only):** Build/package, unit/schema validate, and block on Trivy CVE/misconfiguration gates with zero registry write permissions.
   - **Stage 2 (write + OIDC):** Reject overwrite of existing SemVer tags in GHCR, push with OCI provenance + SBOM (images), sign `@sha256:...` digest via Cosign OIDC, and verify against exact issuer + restricted ref regex (`tags/<prefix>.+|heads/(main|development)`).
5. **Script-Injection Hygiene:** Bind `${{ inputs.* }}` and dynamic outputs via `env:` variables rather than interpolating directly into `run:` shell commands.

### Pillar 4 — Unified Toolchains (Single Source of Truth)
| Tool / Runtime | Standard Version / Source of Truth |
|---|---|
| Python | `3.13` via `astral-sh/setup-uv` (`version: "0.11.24"`, `enable-cache: true`) |
| Node.js | `.node-version` (`22`) |
| pnpm | `packageManager` field in `package.json` (never duplicated in workflow YAML) |
| OpenTofu | `1.10.0` (`tofu_wrapper: false`) |
| Helm | `v3.17.0` + `helm-unittest` `v0.7.1` |
| `kubeconform` | `v0.6.7` (inline SHA-256 verified) |
| `actionlint` | `v1.7.12` (inline SHA-256 verified) |
| Trivy | `aquasecurity/trivy-action` (40-char SHA pinned) |

### Pillar 5 — Caching, Parallelism & Private-Repo Quota Governance
1. **Mandatory `timeout-minutes` on EVERY job:** `5` min (gates/docs/actionlint), `10` min (lint/validate/deploy), `15` min (tests/Docker builds), `20` min (OpenTofu plan/apply).
2. **Standardized `concurrency:`:**
   - CI workflows: `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`.
   - Release / CD / OpenTofu Apply workflows: `cancel-in-progress: false`.
3. **Active Caching:** `uv` cache, `pnpm` cache, Docker Buildx GHA cache, and `aquasecurity/trivy-action`'s native daily DB cache (`cache: true` in PR CI; `cache: false` in weekly `security-audit.yml` for guaranteed fresh CVE DB pulls).
4. **Repo-Local Composite Actions:** Because cross-repo Reusable Workflows between private repositories are restricted on GitHub Free plans, repeated steps live in repo-local `.github/actions/*`.

### Pillar 6 — Automated Documentation, Workflow & Secret Hygiene
1. `docs-check`: Zero-dependency Python relative Markdown link and `docs/` hygiene validator.
2. `secret-scan`: SHA-pinned `aquasecurity/trivy-action` (`scan-type: fs`, `scanners: secret`) on every PR and push.
3. `actionlint`: Inline SHA-256-verified workflow & embedded `shellcheck` validator on workflow/action changes.

### Pillar 7 — Deterministic CD & Zero-Secret Infrastructure Apply
- **Immutable Artifact Promotion (`website`):** Always builds and uploads `website-dist-<sha>` on `push` to `main`; CD verifies ancestry and promotes the exact artifact before HTTPS smoke testing.
- **Zero-Secret Plan-to-Apply Drift Guard (`utility-reference-sandbox`):** Never uploads raw OpenTofu `tfplan` files as artifacts; hashes sanitized `[.resource_changes[] | {address, actions}]` during `plan` and fails closed on drift during `apply`.

### Pillar 8 — Continuous Vulnerability Monitoring & Quota-Safe Dependabot
- Weekly Sunday 02:00 UTC `security-audit.yml` in all 4 repositories.
- Weekly grouped `.github/dependabot.yml` targeting `development` with `open-pull-requests-limit: 5` in all 4 repositories.

---

## 4. Zero-Downtime Branch Protection Cutover Protocol

When introducing or renaming a required check:
1. Merge the workflow PR while the previous required check still passes on that PR (`ci_config=true` forces both checks to execute).
2. Confirm the new aggregator check appears green on `development`.
3. Switch branch protection rules (`development` and `main`) to the single canonical aggregator name.
4. Validate with a docs-only PR that completes green in `<= 25s`.
