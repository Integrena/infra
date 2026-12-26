# -----------------------------------------------------------------------------
# L1 Foundation — Private GKE Cluster, Shielded Node Pool & Flux CD v2
# -----------------------------------------------------------------------------
resource "google_service_account" "gke_nodes" {
  account_id   = substr(replace("${local.name_prefix}-nodes", "_", "-"), 0, 28)
  display_name = "Least-privilege GKE node SA for ${local.name_prefix}"
  project      = var.project_id
}

resource "google_container_cluster" "cell" {
  name                     = "${local.name_prefix}-gke"
  project                  = var.project_id
  location                 = var.region
  network                  = google_compute_network.cell.id
  subnetwork               = google_compute_subnetwork.gke.id
  remove_default_node_pool = true
  initial_node_count       = 1
  enable_shielded_nodes    = true
  datapath_provider        = "ADVANCED_DATAPATH"

  ip_allocation_policy {}

  release_channel {
    channel = "REGULAR"
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = var.master_ipv4_cidr_block
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.subnet_cidr
      display_name = "private-cell-subnet"
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  database_encryption {
    state    = "ENCRYPTED"
    key_name = google_kms_crypto_key.cell.id
  }

  resource_labels = local.common_labels
}

resource "google_container_node_pool" "workloads" {
  name       = "workloads"
  project    = var.project_id
  location   = var.region
  cluster    = google_container_cluster.cell.name
  node_count = 1

  autoscaling {
    min_node_count = 1
    max_node_count = 5
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type      = var.gke_node_machine_type
    boot_disk_kms_key = google_kms_crypto_key.cell.id
    service_account   = google_service_account.gke_nodes.email
    oauth_scopes      = ["https://www.googleapis.com/auth/cloud-platform"]

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }

    workload_metadata_config {
      mode = "GKE_METADATA"
    }

    metadata = {
      disable-legacy-endpoints = "true"
    }

    labels = local.common_labels
  }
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

  depends_on = [google_container_node_pool.workloads]
}
