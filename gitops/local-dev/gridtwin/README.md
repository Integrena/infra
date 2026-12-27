# Local-Dev GridTwin Overlay (`kind-integrena-local` Only)

Strictly **non-production** Kustomize overlay for deploying the GridTwin Virtual Utility alongside a local `kind-integrena-local` Integrena Cell.

- Never referenced by `charts/integrena-cell/` or `gitops/flux/` production overlays.
- Enforces Kubernetes Pod Security Standards (`Restricted`: non-root UID `10001`, `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `seccompProfile: RuntimeDefault`).
- Uses `just local-gridtwin-up` / `just local-gridtwin-down` (guarded strictly to `kind-integrena-local`).

## Usage

```bash
# From the integrena repo: build and load the non-production GridTwin image
docker build -f apps/gridtwin/Dockerfile -t integrena/gridtwin:local .
kind load docker-image integrena/gridtwin:local --name integrena-local

# From the infra repo: deploy or tear down the local-dev overlay
just local-gridtwin-up
just local-gridtwin-down
```
