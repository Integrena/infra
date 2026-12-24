# T4 — Mega / Sovereign Utility Infrastructure Profile (15M+ meters · National / Multi-OpCo)
locals {
  tier_name = "t4-mega"

  aws = {
    foundation = {
      eks_node_instance_types = ["r7i.4xlarge"]
      eks_node_desired_size   = 12
      eks_node_min_size       = 8
      eks_node_max_size       = 60
    }
    data = {
      postgres_instance_class = "db.r6g.4xlarge"
    }
  }

  azure = {
    foundation = {}
    data = {
      postgres_sku_name = "MO_Standard_E16ds_v5"
    }
  }

  gcp = {
    foundation = {
      gke_node_machine_type = "n2-highmem-16"
    }
    data = {}
  }

  oci = {
    foundation = {
      oke_node_ocpus      = 16
      oke_node_memory_gbs = 128
      oke_node_count      = 12
    }
    data = {
      psql_instance_count = 3
      psql_ocpu_count     = 16
      psql_memory_gbs     = 128
    }
  }
}
