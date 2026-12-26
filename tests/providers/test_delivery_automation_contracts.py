"""Contract tests for Terragrunt 2-layer stacks, AWS L1 Karpenter, Infracost, Release Please, and Dev DX."""

from __future__ import annotations

import json

import yaml
from _contract_helpers import CHART_DIR, OBS_CHART_DIR, PROVIDERS_DIR, REPO_ROOT, TERRAGRUNT_DIR


def test_aws_karpenter_manifest_hardens_nodes_in_l1_manifests_dir() -> None:
    manifest = PROVIDERS_DIR / "aws" / "manifests" / "karpenter-nodepool.yaml"
    assert manifest.is_file()
    docs = list(yaml.safe_load_all(manifest.read_text(encoding="utf-8")))
    assert len(docs) == 2
    assert docs[0]["kind"] == "NodePool"
    assert docs[1]["kind"] == "EC2NodeClass"
    assert docs[1]["spec"]["metadataOptions"]["httpTokens"] == "required"
    assert docs[1]["spec"]["blockDeviceMappings"][0]["ebs"]["encrypted"] is True


def test_terragrunt_root_configures_opentofu_isolated_state_multicloud_tags() -> None:
    root_hcl = (TERRAGRUNT_DIR / "root.hcl").read_text(encoding="utf-8")
    assert 'terraform_binary = "tofu"' in root_hcl
    assert "path_relative_to_include()" in root_hcl
    assert "basename(get_terragrunt_dir())" in root_hcl
    assert "encrypt      = true" in root_hcl
    assert "tags = local.aws_tags" in root_hcl
    assert "freeform_tags = local.underscore_tags" in root_hcl
    assert "labels = local.underscore_tags" in root_hcl
    assert '"integrena.io/cell-id"' in root_hcl
    assert '"integrena.io/tenancy-mode"' in root_hcl
    assert "integrena_cell_id" in root_hcl
    assert "integrena_tenancy_mode" in root_hcl
    assert "integrena:" not in root_hcl
    assert "state_endpoint" in root_hcl
    assert "cell_id" in root_hcl
    assert "tenancy_mode" in root_hcl
    assert '"dedicated"' in root_hcl
    assert "utility_id" not in root_hcl
    assert "single_tenant" not in root_hcl


def test_terragrunt_aws_managed_example_wires_foundation_dependency() -> None:
    managed_l1 = (TERRAGRUNT_DIR / "examples" / "aws-managed" / "foundation" / "terragrunt.hcl").read_text(
        encoding="utf-8"
    )
    managed_l2 = (TERRAGRUNT_DIR / "examples" / "aws-managed" / "data" / "terragrunt.hcl").read_text(encoding="utf-8")
    assert "/providers/aws/foundation" in managed_l1
    assert "/providers/aws/data" in managed_l2
    assert 'dependency "foundation"' in managed_l2
    assert 'config_path = "../foundation"' in managed_l2
    assert "dependency.foundation.outputs.foundation_context.vpc_id" in managed_l2


def test_terragrunt_aws_pure_k8s_example_omits_cloud_data_layer() -> None:
    pure_k8s_l1 = (TERRAGRUNT_DIR / "examples" / "aws-pure-k8s" / "foundation" / "terragrunt.hcl").read_text(
        encoding="utf-8"
    )
    assert "/providers/aws/foundation" in pure_k8s_l1
    assert not (TERRAGRUNT_DIR / "examples" / "aws-pure-k8s" / "data").exists(), (
        "Cloud Pure-K8s mode must omit L2 cloud data Terraform; Flux gitops/flux/data-services/ owns L2 in-cluster"
    )


def test_terragrunt_tshirt_profiles_cover_all_clouds_both_layers() -> None:
    for tier in ("t1-small", "t2-mid", "t3-large", "t4-mega"):
        profile_hcl = (TERRAGRUNT_DIR / "profiles" / f"{tier}.hcl").read_text(encoding="utf-8")
        assert f'tier_name = "{tier}"' in profile_hcl
        for cloud in ("aws", "azure", "gcp", "oci"):
            assert f"{cloud} = {{" in profile_hcl
        assert profile_hcl.count("foundation = {") == 4
        assert profile_hcl.count("data = {") == 4


def test_infracost_config_covers_all_split_cloud_layers_without_passwords() -> None:
    infracost_raw = (REPO_ROOT / "infracost.yml").read_text(encoding="utf-8")
    assert "password" not in infracost_raw.lower()
    assert "utility_id" not in infracost_raw
    assert "cell_id:" in infracost_raw
    assert "tenancy_mode:" in infracost_raw
    infracost_doc: object = yaml.safe_load(infracost_raw)
    assert isinstance(infracost_doc, dict)
    paths = {p["path"] for p in infracost_doc["projects"]}
    assert {
        "providers/aws/foundation",
        "providers/aws/data",
        "providers/azure/foundation",
        "providers/azure/data",
        "providers/gcp/foundation",
        "providers/gcp/data",
    }.issubset(paths)


def test_release_please_manifest_matches_chart_versions() -> None:
    rp_config: object = json.loads((REPO_ROOT / "release-please-config.json").read_text(encoding="utf-8"))
    rp_manifest: object = json.loads((REPO_ROOT / ".release-please-manifest.json").read_text(encoding="utf-8"))
    assert isinstance(rp_config, dict) and isinstance(rp_manifest, dict)
    assert rp_config["packages"]["observability"]["component"] == "obs"

    cell_chart: object = yaml.safe_load((CHART_DIR / "Chart.yaml").read_text(encoding="utf-8"))
    obs_chart: object = yaml.safe_load((OBS_CHART_DIR / "Chart.yaml").read_text(encoding="utf-8"))
    assert isinstance(cell_chart, dict) and isinstance(obs_chart, dict)
    assert rp_manifest["charts/integrena-cell"] == cell_chart["version"]
    assert rp_manifest["charts/integrena-observability"] == obs_chart["version"]


def test_dev_dx_tooling_scopes_tilt_to_local_kind_context() -> None:
    assert (REPO_ROOT / "Justfile").is_file()
    pre_commit: object = yaml.safe_load((REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    assert isinstance(pre_commit, dict) and len(pre_commit["repos"]) >= 2

    tiltfile = (REPO_ROOT / "Tiltfile").read_text(encoding="utf-8")
    assert "allow_k8s_contexts('kind-integrena-local')" in tiltfile
