"""Contract tests for Enterprise OpenObserve, OTel Collector, OAuth2 Proxy, and Provisioner Helm templates."""

from __future__ import annotations

import jsonschema
import pytest
from _contract_helpers import AIRGAP_DIR, CHART_DIR, deep_merge, load_base_values, load_schema

OBSERVABILITY_TEMPLATES: tuple[str, ...] = (
    "observability-openobserve.yaml",
    "observability-otel-collector.yaml",
    "observability-otel-node-agent.yaml",
    "observability-oauth2-proxy.yaml",
    "observability-provisioner-job.yaml",
)


def _read_template(name: str) -> str:
    return (CHART_DIR / "templates" / name).read_text(encoding="utf-8")


def test_observability_stack_enabled_profile_validates_against_schema() -> None:
    schema = load_schema()
    base = load_base_values()
    override: dict[str, object] = {
        "observability": {
            "openobserve": {
                "enabled": True,
                "replicaCount": 2,
                "minAvailable": 1,
                "retentionDays": 30,
                "cacheSizeLimit": "1Gi",
                "s3": {
                    "endpoint": "https://s3.us-east-1.amazonaws.com",
                    "bucket": "utility-cell-observability",
                    "region": "us-east-1",
                    "provider": "s3",
                    "forcePathStyle": False,
                },
            },
            "otelCollector": {
                "enabled": True,
                "replicaCount": 1,
                "enableKubernetesMetrics": True,
                "nodeAgent": {"enabled": False, "enableHostPodLogs": False, "kubeletInsecureSkipVerify": False},
            },
            "oauth2Proxy": {
                "enabled": True,
                "replicaCount": 2,
                "minAvailable": 1,
                "clientId": "integrena-observability",
                "oidcGroupsClaim": "groups",
                "allowedGroup": "/devops",
                "ingress": {
                    "enabled": True,
                    "host": "obs.utility.internal",
                    "tlsSecretName": "integrena-obs-tls",
                },
            },
            "provisioner": {
                "enabled": True,
                "useArgoPostSyncHook": True,
                "org": "default",
            },
        }
    }
    jsonschema.validate(instance=deep_merge(base, override), schema=schema)


@pytest.mark.parametrize(
    "override",
    [
        {"observability": {"openobserve": {"image": {"tag": "latest"}}}},
        {"observability": {"openobserve": {"retentionDays": 0}}},
        {"observability": {"openobserve": {"s3": {"provider": "local-disk"}}}},
        {"observability": {"openobserve": {"unknownKey": True}}},
        {"observability": {"otelCollector": {"image": {"tag": "latest"}}}},
        {"observability": {"otelCollector": {"kubernetesApiEgressCidrs": []}}},
        {"observability": {"otelCollector": {"nodeAgent": {"unknownField": True}}}},
        {"observability": {"oauth2Proxy": {"image": {"tag": "latest"}}}},
        {"observability": {"oauth2Proxy": {"allowedGroup": ""}}},
        {"observability": {"provisioner": {"image": {"tag": "latest"}}}},
    ],
    ids=[
        "openobserve-latest-tag",
        "openobserve-zero-retention",
        "openobserve-invalid-s3-provider",
        "openobserve-unknown-key",
        "otel-collector-latest-tag",
        "otel-collector-empty-k8s-cidrs",
        "otel-node-agent-unknown-key",
        "oauth2-proxy-latest-tag",
        "oauth2-proxy-empty-group",
        "provisioner-latest-tag",
    ],
)
def test_observability_schema_rejects_insecure_overrides(override: dict[str, object]) -> None:
    schema = load_schema()
    base = load_base_values()
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=deep_merge(base, override), schema=schema)


def test_openobserve_template_enforces_stateless_ha_storage() -> None:
    raw = _read_template("observability-openobserve.yaml")
    for required_token in (
        "name: ZO_LOCAL_MODE",
        'value: "false"',
        "name: ZO_META_STORE",
        'value: "postgres"',
        "name: ZO_S3_BUCKET_NAME",
        "name: ZO_COMPACT_DATA_RETENTION_DAYS",
        "sizeLimit: {{ $o2.cacheSizeLimit }}",
        "kind: PodDisruptionBudget",
    ):
        assert required_token in raw, f"Missing required OpenObserve HA token: {required_token}"


def test_openobserve_template_enforces_eso_peer_bulkhead() -> None:
    raw = _read_template("observability-openobserve.yaml")
    for required_token in (
        "kind: ExternalSecret",
        "bulkhead-openobserve",
        'include "integrena-cell.netpol.egress.postgres"',
        'include "integrena-cell.netpol.egress.objectStore"',
    ):
        assert required_token in raw, f"Missing required OpenObserve security token: {required_token}"
    egress_section = raw.split("  egress:", maxsplit=1)[1]
    assert "app.kubernetes.io/name: integrena-openobserve" in egress_section


def test_otel_collector_gateway_enforces_restricted_pss_without_hostpath() -> None:
    raw = _read_template("observability-otel-collector.yaml")
    assert "hostPath:" not in raw, "Default OTel Collector Deployment must not mount hostPath (Restricted PSS)"
    for required_token in (
        "kind: Deployment",
        "k8s_cluster:",
        "k8sobjects:",
        "k8sattributes:",
        'stream-name: "k8s_events"',
        "kind: ExternalSecret",
        "bulkhead-otel-collector",
    ):
        assert required_token in raw, f"Missing required OTel Collector token: {required_token}"


def test_otel_node_agent_uses_cluster_ca_without_hardcoded_tls_bypass() -> None:
    raw = _read_template("observability-otel-node-agent.yaml")
    assert "insecure_skip_verify: true" not in raw
    for required_token in (
        "kind: DaemonSet",
        "kubeletstats:",
        "ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt",
        "filelog:",
        "bulkhead-otel-node-agent",
    ):
        assert required_token in raw, f"Missing required OTel node agent token: {required_token}"


def test_otel_collector_cluster_role_forbids_secrets_nodes_proxy_writes() -> None:
    raw = _read_template("observability-otel-collector.yaml")
    rbac_section = raw.split("kind: ClusterRoleBinding", maxsplit=1)[0]
    assert '"secrets"' not in rbac_section
    assert '"nodes/proxy"' not in rbac_section
    assert 'apiGroups: ["events.k8s.io"]' in rbac_section
    for forbidden_verb in ('"create"', '"update"', '"patch"', '"delete"'):
        assert forbidden_verb not in rbac_section


def test_oauth2_proxy_template_enforces_oidc_group_rbac() -> None:
    raw = _read_template("observability-oauth2-proxy.yaml")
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
    raw = _read_template("observability-oauth2-proxy.yaml")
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
    raw = _read_template(template_name)
    assert "\n    - ports:\n" not in raw, f"Peerless egress rule found in {template_name}"


def test_otel_netpol_helper_allows_in_namespace_collector_egress() -> None:
    helpers_tpl = _read_template("_helpers_netpol.tpl")
    assert ".Values.observability.otelCollector.enabled" in helpers_tpl
    assert "app.kubernetes.io/name: integrena-otel-collector" in helpers_tpl
    assert "port: 4318" in helpers_tpl


def test_provisioner_job_template_enforces_postsync_zero_trust_bulkhead() -> None:
    raw = _read_template("observability-provisioner-job.yaml")
    for required_token in (
        "kind: Job",
        "argocd.argoproj.io/hook: PostSync",
        "automountServiceAccountToken: false",
        "key: root_user_email",
        "key: root_user_password",
        "bulkhead-obs-provisioner",
    ):
        assert required_token in raw, f"Missing required provisioner Job token: {required_token}"


def test_airgap_image_list_includes_observability_stack_images() -> None:
    raw = (AIRGAP_DIR / "images.txt.example").read_text(encoding="utf-8")
    for image_ref in (
        "openobserve/openobserve:v1.2.0",
        "otel/opentelemetry-collector-contrib:0.140.0",
        "oauth2-proxy/oauth2-proxy:v7.8.1",
        "integrena-observability-provisioner:0.2.0",
    ):
        assert image_ref in raw, f"Missing air-gap image entry: {image_ref}"
