locals {
  name_prefix = "integrena-${var.cell_id}-${var.env}"
  common_labels = merge(
    {
      integrena_cell_id      = var.cell_id
      integrena_tenancy_mode = var.tenancy_mode
      integrena_env          = var.env
      managed_by             = "opentofu"
      integrena_layer        = "l1_foundation"
    },
    var.labels
  )
}

# -----------------------------------------------------------------------------
# 1. Private VPC, Subnet & Private Service Access Peering (Cloud SQL Private IP)
# -----------------------------------------------------------------------------
resource "google_compute_network" "cell" {
  name                    = "${local.name_prefix}-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "gke" {
  name                     = "${local.name_prefix}-gke-subnet"
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.cell.id
  ip_cidr_range            = var.subnet_cidr
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_global_address" "private_service_range" {
  name          = "${local.name_prefix}-psa-range"
  project       = var.project_id
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.cell.id
}

resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = google_compute_network.cell.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_service_range.name]
}

# -----------------------------------------------------------------------------
# 2. Cloud KMS Customer-Managed Encryption Key (90-day rotation)
# -----------------------------------------------------------------------------
resource "google_kms_key_ring" "cell" {
  name     = "${local.name_prefix}-keyring"
  project  = var.project_id
  location = var.region
}

resource "google_kms_crypto_key" "cell" {
  name            = "${local.name_prefix}-cmek"
  key_ring        = google_kms_key_ring.cell.id
  rotation_period = "7776000s" # 90 days

  lifecycle {
    prevent_destroy = true
  }
}

# -----------------------------------------------------------------------------
# 3. Private GKE Cluster + Shielded Workload Node Pool + ESO Workload Identity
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

resource "google_service_account" "eso" {
  account_id   = trim(substr(replace("ig-${var.cell_id}-${var.env}-eso", "_", "-"), 0, 28), "-")
  display_name = "ESO Secret Manager reader for ${local.name_prefix}"
  project      = var.project_id
}

resource "google_service_account_iam_member" "eso_workload_identity" {
  service_account_id = google_service_account.eso.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[external-secrets/external-secrets]"
}

resource "google_project_iam_member" "eso_secret_accessor" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.eso.email}"
}

resource "helm_release" "argocd" {
  count            = var.bootstrap_argocd ? 1 : 0
  name             = "argocd"
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  version          = var.argocd_chart_version
  namespace        = "argocd"
  create_namespace = true
  atomic           = true
  wait             = true
  values           = [file("${path.module}/../../../gitops/argocd/argocd-values.yaml")]

  depends_on = [google_container_node_pool.workloads]
}
