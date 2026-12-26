# -----------------------------------------------------------------------------
# L1 Foundation — Private OKE Cluster (VCN-Native Pod Networking) & Flux CD v2
# -----------------------------------------------------------------------------
resource "oci_containerengine_cluster" "cell" {
  compartment_id     = var.compartment_id
  name               = "${local.name_prefix}-oke"
  vcn_id             = oci_core_vcn.cell.id
  kubernetes_version = var.oke_kubernetes_version
  kms_key_id         = oci_kms_key.cell.id

  cluster_pod_network_options {
    cni_type = "OCI_VCN_IP_NATIVE"
  }

  endpoint_config {
    is_public_ip_enabled = false
    subnet_id            = oci_core_subnet.oke_endpoint.id
    nsg_ids              = [oci_core_network_security_group.oke_endpoint.id]
  }

  options {
    add_ons {
      is_kubernetes_dashboard_enabled = false
    }
    kubernetes_network_config {
      pods_cidr     = var.pods_cidr
      services_cidr = var.services_cidr
    }
  }

  freeform_tags = local.common_tags

  depends_on = [oci_identity_policy.cell_service_kms]
}

resource "oci_containerengine_node_pool" "workloads" {
  cluster_id         = oci_containerengine_cluster.cell.id
  compartment_id     = var.compartment_id
  name               = "workloads"
  kubernetes_version = var.oke_kubernetes_version
  node_shape         = var.oke_node_shape

  node_shape_config {
    ocpus         = var.oke_node_ocpus
    memory_in_gbs = var.oke_node_memory_gbs
  }

  node_source_details {
    image_id    = var.oke_node_image_id
    source_type = "image"
  }

  node_config_details {
    size                                = var.oke_node_count
    kms_key_id                          = oci_kms_key.cell.id
    is_pv_encryption_in_transit_enabled = true
    nsg_ids                             = [oci_core_network_security_group.oke_workers.id]

    node_pool_pod_network_option_details {
      cni_type       = "OCI_VCN_IP_NATIVE"
      pod_subnet_ids = [oci_core_subnet.private_pods.id]
    }

    placement_configs {
      availability_domain = var.availability_domain
      subnet_id           = oci_core_subnet.private_app.id
    }

    freeform_tags = local.common_tags
  }

  freeform_tags = local.common_tags
}

resource "helm_release" "flux2" {
  count            = var.bootstrap_flux ? 1 : 0
  name             = "flux2"
  repository       = "oci://ghcr.io/fluxcd-community/charts"
  chart            = "flux2"
  version          = var.flux_chart_version
  namespace        = "flux-system"
  create_namespace = true
  atomic           = true
  wait             = true
  values           = [file("${path.module}/../../../gitops/flux/install/flux-instance-values.yaml")]

  depends_on = [oci_containerengine_node_pool.workloads]
}
