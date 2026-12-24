# Local kind-integrena-local Kubernetes development loop (Tilt)
# Strictly scoped to local kind context — refuses to deploy to non-kind clusters.
allow_k8s_contexts('kind-integrena-local')

cell_yaml = helm(
    'charts/integrena-cell',
    name='integrena-cell',
    namespace='integrena-cell',
    values=['charts/integrena-cell/ci/dev-values.yaml'],
)
k8s_yaml(cell_yaml)

k8s_resource(
    'integrena-cell-api',
    port_forwards=['8000:8000'],
    labels=['cell-app'],
)
k8s_resource(
    'integrena-cell-web',
    port_forwards=['8080:8080'],
    labels=['cell-app'],
)

local_resource(
    'diag-bundle',
    cmd='uv run --no-project python scripts/ops/diag_bundle.py --namespace integrena-cell --platform-namespace integrena-platform --output /tmp/integrena-diag-bundle.json',
    auto_init=False,
    trigger_mode=TRIGGER_MODE_MANUAL,
    labels=['sre'],
)
