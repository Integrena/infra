"""OpenTofu multi-cloud L1 foundation / L2 data split and on-prem provider contract tests."""

from __future__ import annotations

import re

import pytest
import yaml
from _contract_helpers import CHART_DIR, OBS_CHART_DIR, PROVIDERS_DIR, REPO_ROOT, load_hcl_dir

CLOUD_PROVIDERS = ("aws", "azure", "gcp", "oci")
STANDARD_CELL_ENDPOINT_KEYS = (
    "cluster_name",
    "postgres_host",
    "postgres_port",
    "kafka_bootstrap_servers",
    "object_store_scheme",
    "object_store_endpoint",
    "object_store_bucket",
    "object_store_allow_http",
)


@pytest.mark.parametrize("provider", CLOUD_PROVIDERS)
def test_cloud_providers_split_cleanly_into_l1_foundation_l2_data(provider: str) -> None:
    provider_dir = PROVIDERS_DIR / provider
    # Pure V0 discipline: zero monolithic root *.tf files left at providers/<cloud>/.
    assert list(provider_dir.glob("*.tf")) == [], f"Monolithic root .tf files must be removed from {provider}/"

    for layer in ("foundation", "data"):
        layer_dir = provider_dir / layer
        assert layer_dir.is_dir(), f"Missing {provider}/{layer}/ directory"
        for filename in ("versions.tf", "variables.tf", "outputs.tf"):
            assert (layer_dir / filename).is_file(), f"Missing {provider}/{layer}/{filename}"
        has_resources = any((layer_dir / name).is_file() for name in ("main.tf", "network.tf", "storage.tf"))
        assert has_resources, f"Missing resource .tf files in {provider}/{layer}/"
    assert not (provider_dir / "data" / "data.tf").exists(), f"Avoid stuttering {provider}/data/data.tf; use main.tf"

    foundation_outputs = (provider_dir / "foundation" / "outputs.tf").read_text(encoding="utf-8")
    for required_output in ("foundation_context", "secret_store_config", "argocd_bootstrap_info"):
        pattern = rf'output\s+"{required_output}"\s*\{{'
        assert re.search(pattern, foundation_outputs), f"{provider}/foundation/outputs.tf missing '{required_output}'"

    foundation_hcl = load_hcl_dir(provider_dir / "foundation")
    assert "${path.module}/../../../gitops/argocd/argocd-values.yaml" in foundation_hcl

    data_outputs = (provider_dir / "data" / "outputs.tf").read_text(encoding="utf-8")
    for required_output in ("cell_endpoints", "data_security_outputs"):
        pattern = rf'output\s+"{required_output}"\s*\{{'
        assert re.search(pattern, data_outputs), f"{provider}/data/outputs.tf missing '{required_output}'"
    for endpoint_key in STANDARD_CELL_ENDPOINT_KEYS:
        assert endpoint_key in data_outputs, f"{provider}/data/outputs.tf missing cell_endpoints.{endpoint_key}"


def test_onprem_provider_exposes_standardized_contract() -> None:
    provider_dir = PROVIDERS_DIR / "onprem"
    for filename in ("versions.tf", "variables.tf", "outputs.tf", "main.tf"):
        assert (provider_dir / filename).is_file(), f"Missing onprem/{filename}"
    outputs_hcl = (provider_dir / "outputs.tf").read_text(encoding="utf-8")
    for required_output in ("cell_endpoints", "secret_store_config", "argocd_bootstrap_info"):
        assert re.search(rf'output\s+"{required_output}"\s*\{{', outputs_hcl)
    for endpoint_key in STANDARD_CELL_ENDPOINT_KEYS:
        assert endpoint_key in outputs_hcl


def test_aws_provider_hardening_controls() -> None:
    aws_hcl = load_hcl_dir(PROVIDERS_DIR / "aws")
    for token in (
        'resource "aws_route_table" "private"',
        'resource "aws_vpc_endpoint" "s3"',
        'resource "aws_eks_node_group" "cell"',
        'resource "aws_launch_template" "eks_nodes"',
        'http_tokens                 = "required"',
        'resource "aws_iam_openid_connect_provider" "eks"',
        'resource "aws_iam_role" "eso"',
        'resource "aws_iam_role" "batch_worker"',
        'resource "aws_iam_role" "api_readonly"',
        'resource "aws_s3_bucket_logging" "data"',
        'resource "aws_s3_bucket_policy" "data"',
        "logs.${var.aws_region}.amazonaws.com",
        "performance_insights_enabled        = true",
        "client_authentication {",
        "iam = true",
        "depends_on = [aws_eks_node_group.cell]",
    ):
        assert token in aws_hcl, f"AWS provider missing hardening requirement: {token}"


def test_azure_provider_hardening_controls() -> None:
    azure_hcl = load_hcl_dir(PROVIDERS_DIR / "azure")
    for token in (
        'resource "azurerm_kubernetes_cluster_node_pool" "workloads"',
        'resource "azurerm_private_endpoint" "key_vault"',
        'resource "azurerm_private_endpoint" "storage_blob"',
        'resource "azurerm_private_endpoint" "eventhub"',
        'sku                           = "Premium"',
        "privatelink.vaultcore.azure.net",
        "privatelink.blob.core.windows.net",
        "privatelink.servicebus.windows.net",
        "private_dns_zone_group",
        "infrastructure_encryption_enabled = true",
        'standby_availability_zone = "2"',
        'name      = "require_secure_transport"',
        "depends_on = [azurerm_kubernetes_cluster_node_pool.workloads]",
    ):
        assert token in azure_hcl, f"Azure provider missing hardening requirement: {token}"


def test_gcp_provider_hardening_controls() -> None:
    gcp_hcl = load_hcl_dir(PROVIDERS_DIR / "gcp")
    for token in (
        'resource "google_container_node_pool" "workloads"',
        "boot_disk_kms_key = google_kms_crypto_key.cell.id",
        'resource "google_service_networking_connection" "private_vpc_connection"',
        'resource "google_service_account" "eso"',
        'resource "google_service_account" "batch_worker"',
        'resource "google_service_account" "api_readonly"',
        "roles/iam.workloadIdentityUser",
        "ip_allocation_policy {}",
        'mode = "GKE_METADATA"',
        "enable_secure_boot          = true",
        "depends_on = [google_container_node_pool.workloads]",
    ):
        assert token in gcp_hcl, f"GCP provider missing hardening requirement: {token}"


def test_oci_provider_hardening_controls() -> None:
    oci_hcl = load_hcl_dir(PROVIDERS_DIR / "oci")
    for token in (
        "prohibit_public_ip_on_vnic = true",
        "prohibit_internet_ingress  = true",
        'resource "oci_core_service_gateway" "cell"',
        'resource "oci_core_route_table" "private_data"',
        'resource "oci_core_security_list" "private_deny_default"',
        "security_list_ids          = [oci_core_security_list.private_deny_default.id]",
        'resource "oci_logging_log" "vcn_flow"',
        'service     = "flowlogs"',
        'protection_mode     = "HSM"',
        'resource "oci_identity_policy" "cell_service_kms"',
        'resource "oci_identity_policy" "psql_secret_read"',
        "Allow service objectstorage-${var.region} to use keys",
        "Allow service oke to use keys",
        "Allow service streaming to use keys",
        "Allow service psql to read secret-bundles",
        'access_type           = "NoPublicAccess"',
        'versioning            = "Enabled"',
        "object_events_enabled = true",
        "time_rule_locked = var.worm_rule_lock_at_utc",
        'cni_type = "OCI_VCN_IP_NATIVE"',
        "node_pool_pod_network_option_details {",
        "pod_subnet_ids = [oci_core_subnet.private_pods.id]",
        "is_kubernetes_dashboard_enabled = false",
        "is_public_ip_enabled = false",
        "is_pv_encryption_in_transit_enabled = true",
        'password_type  = "VAULT_SECRET"',
        "is_regionally_durable = true",
        "auto_create_topics_enable = false",
        "depends_on = [oci_containerengine_node_pool.workloads]",
    ):
        assert token in oci_hcl, f"OCI provider missing hardening requirement: {token}"


def test_canonical_kafka_topics_declared_across_providers() -> None:
    expected_topics = (
        "energy.outages.realtime",
        "energy.outages.realtime.dlq",
        "energy.commands.inbound",
        "energy.commands.inbound.dlq",
        "energy.hes.command_responses",
        "energy.hes.command_responses.dlq",
    )
    azure_hcl = load_hcl_dir(PROVIDERS_DIR / "azure" / "data")
    oci_hcl = load_hcl_dir(PROVIDERS_DIR / "oci" / "data")
    strimzi_docs = list(
        yaml.safe_load_all((PROVIDERS_DIR / "onprem" / "manifests" / "kafka-cluster.yaml").read_text(encoding="utf-8"))
    )
    strimzi_topics = {
        doc["metadata"]["name"]
        for doc in strimzi_docs
        if isinstance(doc, dict)
        and doc.get("kind") == "KafkaTopic"
        and isinstance(doc.get("metadata"), dict)
        and isinstance(doc["metadata"].get("name"), str)
    }
    for topic in expected_topics:
        assert f'"{topic}"' in azure_hcl, f"Azure data provider missing topic: {topic}"
        assert f'"{topic}"' in oci_hcl, f"OCI data provider missing topic: {topic}"
        assert topic in strimzi_topics, f"On-prem Strimzi manifest missing topic: {topic}"


def test_onprem_reference_cr_manifests_match_outputs() -> None:
    manifests_dir = PROVIDERS_DIR / "onprem" / "manifests"
    expected_files = (
        "postgres-cluster.yaml",
        "postgres-pooler.yaml",
        "kafka-cluster.yaml",
        "minio-tenant.yaml",
        "cluster-secret-store.yaml",
    )
    for filename in expected_files:
        path = manifests_dir / filename
        assert path.is_file(), f"Missing On-Prem CR manifest: {filename}"
        docs = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
        assert len(docs) >= 1 and all(isinstance(d, dict) for d in docs)

    assert "name: integrena-pg" in (manifests_dir / "postgres-cluster.yaml").read_text(encoding="utf-8")
    pooler_doc: object = yaml.safe_load((manifests_dir / "postgres-pooler.yaml").read_text(encoding="utf-8"))
    assert isinstance(pooler_doc, dict)
    assert pooler_doc["kind"] == "Pooler"
    assert pooler_doc["metadata"]["name"] == "integrena-pg-pooler-rw"
    assert pooler_doc["spec"]["cluster"]["name"] == "integrena-pg"
    assert pooler_doc["spec"]["instances"] >= 2
    assert pooler_doc["spec"]["pgbouncer"]["poolMode"] == "transaction"
    pooler_pod_spec = pooler_doc["spec"]["template"]["spec"]
    assert pooler_pod_spec["automountServiceAccountToken"] is False
    assert pooler_pod_spec["securityContext"]["runAsNonRoot"] is True
    pooler_ctr = pooler_pod_spec["containers"][0]
    assert pooler_ctr["securityContext"]["allowPrivilegeEscalation"] is False
    assert pooler_ctr["securityContext"]["readOnlyRootFilesystem"] is True
    assert pooler_ctr["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert "ephemeral-storage" in pooler_ctr["resources"]["limits"]
    assert "name: integrena-kafka" in (manifests_dir / "kafka-cluster.yaml").read_text(encoding="utf-8")
    assert "integrena-worm-data" in (manifests_dir / "minio-tenant.yaml").read_text(encoding="utf-8")
    assert "name: cell-secret-store" in (manifests_dir / "cluster-secret-store.yaml").read_text(encoding="utf-8")


def test_all_provider_modules_use_neutral_cell_id_tenancy_mode_contract() -> None:
    module_dirs = [p.parent for p in sorted(PROVIDERS_DIR.rglob("versions.tf"))]
    assert len(module_dirs) == 9
    for mod_dir in module_dirs:
        hcl = load_hcl_dir(mod_dir)
        assert 'variable "cell_id"' in hcl, f"{mod_dir} missing variable cell_id"
        assert 'variable "tenancy_mode"' in hcl, f"{mod_dir} missing variable tenancy_mode"
        assert 'contains(["dedicated", "multi_tenant"], var.tenancy_mode)' in hcl, (
            f"{mod_dir} missing RuntimeSettings-aligned tenancy_mode validation"
        )
        assert "utility_id" not in hcl, f"{mod_dir} still references legacy utility_id"
        assert "single_tenant" not in hcl, f"{mod_dir} must use 'dedicated' (matching TenancyMode.DEDICATED)"
        if mod_dir.name in ("foundation", "onprem"):
            outputs_hcl = (mod_dir / "outputs.tf").read_text(encoding="utf-8")
            assert 'secret_store_ref = "cell-secret-store"' in outputs_hcl, (
                f"{mod_dir}/outputs.tf must export cell-secret-store"
            )
            assert "utility-secret-store" not in outputs_hcl
            assert "cell_id" in outputs_hcl
            assert "tenancy_mode" in outputs_hcl
    for cloud in ("azure", "oci"):
        data_vars = (PROVIDERS_DIR / cloud / "data" / "variables.tf").read_text(encoding="utf-8")
        assert 'variable "kafka_topics"' in data_vars, f"{cloud}/data must parameterize kafka_topics (OCP)"


def test_dependabot_terraform_directories_match_all_provider_modules() -> None:
    dependabot_doc: object = yaml.safe_load((REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    assert isinstance(dependabot_doc, dict)
    tf_updates = [u for u in dependabot_doc["updates"] if u.get("package-ecosystem") == "terraform"]
    assert len(tf_updates) == 1
    configured = set(tf_updates[0]["directories"])
    discovered = {f"/{p.parent.relative_to(REPO_ROOT).as_posix()}" for p in PROVIDERS_DIR.rglob("versions.tf")}
    assert configured == discovered
    for entry in dependabot_doc["updates"]:
        assert entry["cooldown"]["default-days"] == 7
        assert entry["open-pull-requests-limit"] <= 2
        assert any("version-update:semver-major" in rule.get("update-types", []) for rule in entry.get("ignore", []))
    auto_merge_doc: object = yaml.safe_load(
        (REPO_ROOT / ".github" / "workflows" / "dependabot-auto-merge.yml").read_text(encoding="utf-8")
    )
    assert isinstance(auto_merge_doc, dict)
    assert "Infra CI" in auto_merge_doc[True]["workflow_run"]["workflows"]


def test_helm_charts_define_helmignore_excluding_ci_tests() -> None:
    for chart_dir in (CHART_DIR, OBS_CHART_DIR):
        ignore_file = chart_dir / ".helmignore"
        assert ignore_file.is_file(), f"Missing {ignore_file}"
        lines = {line.strip() for line in ignore_file.read_text(encoding="utf-8").splitlines()}
        assert "ci/" in lines
        assert "tests/" in lines
