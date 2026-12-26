"""Contract tests for dedicated charts/integrena-observability Helm chart."""

from __future__ import annotations

import json

import jsonschema
import pytest
import yaml
from _contract_helpers import AIRGAP_DIR, CHART_DIR, OBS_CHART_DIR, REPO_ROOT, deep_merge

OBSERVABILITY_TEMPLATES: tuple[str, ...] = (
    "network-policy-base.yaml",
    "openobserve.yaml",
    "otel-collector.yaml",
    "otel-node-agent.yaml",
    "kube-state-metrics.yaml",
    "oauth2-proxy.yaml",
    "provisioner-job.yaml",
)


def _load_obs_schema() -> dict[str, object]:
    loaded: object = json.loads((OBS_CHART_DIR / "values.schema.json").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _load_obs_base_values() -> dict[str, object]:
    loaded: object = yaml.safe_load((OBS_CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _read_obs_template(name: str) -> str:
    return (OBS_CHART_DIR / "templates" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("profile_name", ["agent-values.yaml", "central-values.yaml", "standalone-values.yaml"])
def test_observability_chart_profiles_conform_to_strict_schema(profile_name: str) -> None:
    schema = _load_obs_schema()
    base = _load_obs_base_values()
    override: object = yaml.safe_load((OBS_CHART_DIR / "ci" / profile_name).read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    jsonschema.validate(instance=deep_merge(base, override), schema=schema)


@pytest.mark.parametrize(
    "override",
    [
        {"global": {"utilityId": "legacy-utility"}},
        {"global": {"tenancyMode": "hybrid"}},
        {"global": {"tenancyMode": "single_tenant"}},
        {"security": {"runAsNonRoot": False}},
        {"security": {"runAsUser": 500}},
        {"openobserve": {"image": {"tag": "latest"}}},
        {"openobserve": {"retentionDays": 0}},
        {"openobserve": {"s3": {"provider": "local-disk"}}},
        {"openobserve": {"unknownKey": True}},
        {"otelCollector": {"image": {"tag": "latest"}}},
        {"otelCollector": {"kubernetesApiEgressCidrs": []}},
        {"otelCollector": {"nodeAgent": {"unknownField": True}}},
        {"kubeStateMetrics": {"image": {"tag": "latest"}}},
        {"kubeStateMetrics": {"unknownField": True}},
        {"oauth2Proxy": {"image": {"tag": "latest"}}},
        {"oauth2Proxy": {"allowedGroup": ""}},
        {"provisioner": {"image": {"tag": "latest"}}},
    ],
    ids=[
        "legacy-global-utilityId",
        "invalid-tenancy-mode",
        "deprecated-single-tenant-alias",
        "root-user",
        "low-uid",
        "openobserve-latest-tag",
        "openobserve-zero-retention",
        "openobserve-invalid-s3-provider",
        "openobserve-unknown-key",
        "otel-collector-latest-tag",
        "otel-collector-empty-k8s-cidrs",
        "otel-node-agent-unknown-key",
        "kube-state-metrics-latest-tag",
        "kube-state-metrics-unknown-key",
        "oauth2-proxy-latest-tag",
        "oauth2-proxy-empty-group",
        "provisioner-latest-tag",
    ],
)
def test_observability_schema_rejects_insecure_overrides(override: dict[str, object]) -> None:
    schema = _load_obs_schema()
    base = _load_obs_base_values()
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=deep_merge(base, override), schema=schema)


def test_openobserve_template_enforces_stateless_ha_storage() -> None:
    raw = _read_obs_template("openobserve.yaml")
    for required_token in (
        "name: ZO_LOCAL_MODE",
        'value: "false"',
        "name: ZO_META_STORE",
        'value: "postgres"',
        "name: ZO_S3_BUCKET_NAME",
        "name: ZO_COMPACT_DATA_RETENTION_DAYS",
        "sizeLimit: {{ $o2.cacheSizeLimit }}",
        "openobserve.replicaCount must be 1 when openobserve.mode=single",
        "kind: PodDisruptionBudget",
    ):
        assert required_token in raw, f"Missing required OpenObserve HA token: {required_token}"


def test_openobserve_template_enforces_eso_peer_bulkhead() -> None:
    raw = _read_obs_template("openobserve.yaml")
    for required_token in (
        "kind: ExternalSecret",
        "bulkhead-openobserve",
        'include "integrena-observability.netpol.egress.postgres"',
        'include "integrena-observability.netpol.egress.objectStore"',
    ):
        assert required_token in raw, f"Missing required OpenObserve security token: {required_token}"
    egress_section = raw.split("  egress:", maxsplit=1)[1]
    assert "app.kubernetes.io/name: integrena-openobserve" in egress_section


def test_otel_collector_gateway_enforces_restricted_pss_without_hostpath() -> None:
    raw = _read_obs_template("otel-collector.yaml")
    otel_cfg = _read_obs_template("_helpers_otel.tpl")
    assert "hostPath:" not in raw, "Default OTel Collector Deployment must not mount hostPath (Restricted PSS)"
    assert "k8s_cluster:" not in raw
    assert "k8s_cluster:" not in otel_cfg, (
        "OTel Collector must not duplicate kube-state-metrics via k8s_cluster receiver"
    )
    for required_token in (
        "kind: Deployment",
        "otelCollector.replicaCount must be 1",
        "otelCollector.openobserveEndpoint is required",
        "checksum/config: {{ $renderedConfig | sha256sum }}",
        "kind: ExternalSecret",
        "bulkhead-otel-collector",
    ):
        assert required_token in raw, f"Missing required OTel Collector token: {required_token}"
    for required_cfg_token in (
        "prometheus:",
        "job_name: kube-state-metrics",
        "k8sobjects:",
        "k8sattributes:",
        "transform/k8s_events:",
        "key: k8s.cluster.name",
        "key: integrena.cell_id",
        "key: integrena.tenancy_mode",
        'stream-name: "k8s_events"',
    ):
        assert required_cfg_token in otel_cfg, f"Missing required OTel config helper token: {required_cfg_token}"
    assert "utility_id" not in otel_cfg
    assert "utilityId" not in otel_cfg
    helpers_tpl = _read_obs_template("_helpers.tpl")
    assert "integrena.io/cell-id:" in helpers_tpl
    assert "integrena.io/tenancy-mode:" in helpers_tpl
    assert "utilityId" not in helpers_tpl
    base = _load_obs_base_values()
    assert base["externalSecrets"]["secretStoreRef"]["name"] == "cell-secret-store"


def test_kube_state_metrics_enforces_restricted_pss_zero_secrets_rbac() -> None:
    raw = _read_obs_template("kube-state-metrics.yaml")
    rbac_section = raw.split("kind: ClusterRoleBinding", maxsplit=1)[0]
    assert "- secrets" not in rbac_section
    assert "- configmaps" not in rbac_section
    for forbidden_verb in ('"create"', '"update"', '"patch"', '"delete"'):
        assert forbidden_verb not in rbac_section
    for required_token in (
        "kind: Deployment",
        'include "integrena-observability.podSecurityContext"',
        'include "integrena-observability.containerSecurityContext"',
        "bulkhead-kube-state-metrics",
        "port: 8080",
    ):
        assert required_token in raw, f"Missing required kube-state-metrics token: {required_token}"


def test_otel_node_agent_uses_node_ip_cluster_ca_without_hardcoded_tls_bypass() -> None:
    raw = _read_obs_template("otel-node-agent.yaml")
    otel_cfg = _read_obs_template("_helpers_otel.tpl")
    assert "insecure_skip_verify: true" not in raw
    assert "insecure_skip_verify: true" not in otel_cfg
    for required_token in (
        "kind: DaemonSet",
        "otelCollector.openobserveEndpoint is required",
        "checksum/config: {{ $renderedConfig | sha256sum }}",
        "bulkhead-otel-node-agent",
    ):
        assert required_token in raw, f"Missing required OTel node agent token: {required_token}"
    for required_cfg_token in (
        "kubeletstats:",
        'endpoint: "https://${env:K8S_NODE_IP}:10250"',
        "ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt",
        "filelog:",
    ):
        assert required_cfg_token in otel_cfg, f"Missing required OTel node agent config token: {required_cfg_token}"


def test_otel_collector_cluster_role_forbids_secrets_nodes_proxy_writes() -> None:
    raw = _read_obs_template("otel-collector.yaml")
    rbac_section = raw.split("kind: ClusterRoleBinding", maxsplit=1)[0]
    assert '"secrets"' not in rbac_section
    assert '"nodes/proxy"' not in rbac_section
    assert 'apiGroups: ["events.k8s.io"]' in rbac_section
    assert '"replicationcontrollers"' in rbac_section
    assert '"resourcequotas"' in rbac_section
    for forbidden_verb in ('"create"', '"update"', '"patch"', '"delete"'):
        assert forbidden_verb not in rbac_section


def test_oauth2_proxy_template_enforces_oidc_group_rbac() -> None:
    raw = _read_obs_template("oauth2-proxy.yaml")
    for required_token in (
        '"--provider=oidc"',
        '"--oidc-issuer-url={{ .Values.endpoints.oidcIssuerUrl }}"',
        '"--oidc-groups-claim={{ $proxy.oidcGroupsClaim }}"',
        '"--allowed-group={{ $proxy.allowedGroup }}"',
        '"--reverse-proxy=true"',
        '"--cookie-secure=true"',
        '"--cookie-httponly=true"',
        "kind: ExternalSecret",
    ):
        assert required_token in raw, f"Missing required OAuth2 Proxy OIDC token: {required_token}"


def test_oauth2_proxy_template_enforces_tls_only_ingress_external_oidc() -> None:
    raw = _read_obs_template("oauth2-proxy.yaml")
    for required_token in (
        "kind: Ingress",
        "tlsSecretName is required",
        "bulkhead-obs-oauth2-proxy",
    ):
        assert required_token in raw, f"Missing required OAuth2 Proxy ingress token: {required_token}"
    external_oidc_rule = raw.split("oidcEgressCidrs", maxsplit=1)[1].split("platformNamespaceSelector", maxsplit=1)[0]
    assert "port: 443" in external_oidc_rule
    assert "port: 8080" not in external_oidc_rule


@pytest.mark.parametrize("template_name", OBSERVABILITY_TEMPLATES)
def test_observability_templates_have_zero_peerless_egress_rules(template_name: str) -> None:
    raw = _read_obs_template(template_name)
    assert "\n    - ports:\n" not in raw, f"Peerless egress rule found in {template_name}"


def test_provisioner_job_template_enforces_postsync_zero_trust_bulkhead() -> None:
    raw = _read_obs_template("provisioner-job.yaml")
    assert ".Values.otelCollector" not in raw, "Provisioner must not couple to otelCollector values"
    for required_token in (
        "kind: Job",
        '"helm.sh/hook": post-install,post-upgrade',
        "automountServiceAccountToken: false",
        "provisioner.openobserveEndpoint is required",
        "$prov.openobserveEgressCidrs",
        "key: root_user_email",
        "key: root_user_password",
        "bulkhead-obs-provisioner",
    ):
        assert required_token in raw, f"Missing required provisioner Job token: {required_token}"


def test_ci_profiles_cover_node_agent_without_hostpath() -> None:
    for profile_name in ("agent-values.yaml", "standalone-values.yaml"):
        override = yaml.safe_load((OBS_CHART_DIR / "ci" / profile_name).read_text(encoding="utf-8"))
        node_agent = override["otelCollector"]["nodeAgent"]
        assert node_agent["enabled"] is True, f"{profile_name} must render otel-node-agent in CI"
        assert node_agent["enableHostPodLogs"] is False, f"{profile_name} must keep hostPath logs disabled in CI"


def test_release_workflow_publishes_both_oci_charts() -> None:
    release_wf = (REPO_ROOT / ".github" / "workflows" / "release-chart.yml").read_text(encoding="utf-8")
    assert "integrena-cell" in release_wf
    assert "integrena-observability" in release_wf
    assert "cosign sign" in release_wf
    assert "cosign verify" in release_wf


def test_provisioner_image_release_workflow_enforces_supply_chain_gates() -> None:
    release_wf = (REPO_ROOT / ".github" / "workflows" / "release-provisioner-image.yml").read_text(encoding="utf-8")
    for required_token in (
        "IMAGE_NAME: integrena-observability-provisioner",
        "DOCKERFILE_PATH: observability/provisioner/Dockerfile",
        "REQUIRED_CI_CHECK: Infra Quality Gates",
        "trivy-action",
        "provenance: true",
        "sbom: true",
        "cosign sign",
        "cosign verify",
    ):
        assert required_token in release_wf, f"Missing supply-chain token: {required_token}"


@pytest.mark.parametrize(
    "template_name",
    [
        "openobserve.yaml",
        "otel-collector.yaml",
        "kube-state-metrics.yaml",
        "oauth2-proxy.yaml",
    ],
)
def test_observability_deployments_reuse_strategy_helper(template_name: str) -> None:
    raw = _read_obs_template(template_name)
    assert 'include "integrena-observability.deploymentStrategySpec"' in raw
    assert "maxUnavailable:" not in raw
    assert "maxSurge:" not in raw


def test_observability_strategy_helper_caps_revision_history_limit() -> None:
    helpers_tpl = _read_obs_template("_helpers.tpl")
    assert "revisionHistoryLimit: 3" in helpers_tpl


def test_integrena_cell_chart_stays_decoupled_from_observability_platform() -> None:
    cell_templates = {p.name for p in (CHART_DIR / "templates").glob("*.yaml")}
    for forbidden in (
        "observability-openobserve.yaml",
        "observability-otel-collector.yaml",
        "observability-otel-node-agent.yaml",
        "observability-oauth2-proxy.yaml",
        "observability-provisioner-job.yaml",
    ):
        assert forbidden not in cell_templates
    netpol_helper = (CHART_DIR / "templates" / "_helpers_netpol.tpl").read_text(encoding="utf-8")
    assert "port: 4317" in netpol_helper
    assert "port: 4318" in netpol_helper


def test_airgap_image_list_includes_observability_stack_images() -> None:
    raw = (AIRGAP_DIR / "manifests" / "images.txt.example").read_text(encoding="utf-8")
    for image_ref in (
        "openobserve/openobserve:v1.2.0",
        "otel/opentelemetry-collector-contrib:0.140.0",
        "kube-state-metrics/kube-state-metrics:v2.14.0",
        "oauth2-proxy/oauth2-proxy:v7.8.1",
        "integrena-observability-provisioner:0.2.0",
    ):
        assert image_ref in raw, f"Missing air-gap image entry: {image_ref}"
