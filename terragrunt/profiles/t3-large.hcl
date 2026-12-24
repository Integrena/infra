# T3 — Large Utility Infrastructure Profile (2M – 15M meters · Tier-1 IOU)
locals {
  tier_name = "t3-large"

  aws = {
    foundation = {
      eks_node_instance_types = ["r7i.2xlarge"]
      eks_node_desired_size   = 6
      eks_node_min_size       = 4
      eks_node_max_size       = 24
    }
    data = {
      postgres_instance_class = "db.r6g.2xlarge"
    }
  }

  azure = {
    foundation = {}
    data = {
      postgres_sku_name = "MO_Standard_E8ds_v5"
    }
  }

  gcp = {
    foundation = {
      gke_node_machine_type = "n2-highmem-8"
    }
    data = {}
  }

  oci = {
    foundation = {
      oke_node_ocpus      = 8
      oke_node_memory_gbs = 64
      oke_node_count      = 6
    }
    data = {
      psql_instance_count = 2
      psql_ocpu_count     = 8
      psql_memory_gbs     = 64
    }
  }
}
