"""OpenTofu multi-cloud and on-prem provider contract tests."""

from __future__ import annotations

import re

import pytest
import yaml
from _contract_helpers import PROVIDERS_DIR, load_hcl_dir


@pytest.mark.parametrize("provider", ["aws", "azure", "gcp", "oci", "onprem"])
def test_opentofu_provider_modules_expose_standardized_contract(provider: str) -> None:
    provider_dir = PROVIDERS_DIR / provider
    for filename in ("versions.tf", "variables.tf", "outputs.tf"):
        assert (provider_dir / filename).is_file(), f"Missing {provider}/{filename}"
    assert (provider_dir / "main.tf").is_file() or (provider_dir / "network.tf").is_file(), (
        f"Missing resource .tf files in {provider}/"
    )

    outputs_hcl = (provider_dir / "outputs.tf").read_text(encoding="utf-8")
    for required_output in ("cell_endpoints", "secret_store_config", "argocd_bootstrap_info"):
        pattern = rf'output\s+"{required_output}"\s*\{{'
        assert re.search(pattern, outputs_hcl), f"{provider}/outputs.tf missing output '{required_output}'"

    for endpoint_key in (
        "cluster_name",
        "postgres_host",
        "postgres_port",
        "kafka_bootstrap_servers",
        "object_store_scheme",
        "object_store_endpoint",
        "object_store_bucket",
        "object_store_allow_http",
    ):
        assert endpoint_key in outputs_hcl, f"{provider}/outputs.tf missing cell_endpoints.{endpoint_key}"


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
        "depends_on = [google_service_networking_connection.private_vpc_connection]",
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
    azure_hcl = load_hcl_dir(PROVIDERS_DIR / "azure")
    oci_hcl = load_hcl_dir(PROVIDERS_DIR / "oci")
    strimzi_docs = list(
        yaml.safe_load_all(
            (PROVIDERS_DIR / "onprem" / "manifests" / "kafka-cluster.yaml").read_text(
                encoding="utf-8"
            )
        )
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
        assert f'"{topic}"' in azure_hcl, f"Azure provider missing topic: {topic}"
        assert f'"{topic}"' in oci_hcl, f"OCI provider missing topic: {topic}"
        assert topic in strimzi_topics, f"On-prem Strimzi manifest missing topic: {topic}"


def test_onprem_reference_cr_manifests_match_outputs() -> None:
    manifests_dir = PROVIDERS_DIR / "onprem" / "manifests"
    expected_files = (
        "postgres-cluster.yaml",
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
    assert "name: integrena-kafka" in (manifests_dir / "kafka-cluster.yaml").read_text(encoding="utf-8")
    assert "integrena-worm-data" in (manifests_dir / "minio-tenant.yaml").read_text(encoding="utf-8")
    assert "name: utility-secret-store" in (manifests_dir / "cluster-secret-store.yaml").read_text(encoding="utf-8")
