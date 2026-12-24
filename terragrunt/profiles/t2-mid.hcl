# T2 — Mid-Size Utility Infrastructure Profile (250K – 2M meters · Regional Utility)
locals {
  tier_name = "t2-mid"

  aws = {
    foundation = {
      eks_node_instance_types = ["m7i.xlarge"]
      eks_node_desired_size   = 3
      eks_node_min_size       = 3
      eks_node_max_size       = 10
    }
    data = {
      postgres_instance_class = "db.r6g.xlarge"
    }
  }

  azure = {
    foundation = {}
    data = {
      postgres_sku_name = "GP_Standard_D4ds_v5"
    }
  }

  gcp = {
    foundation = {
      gke_node_machine_type = "n2-standard-4"
    }
    data = {}
  }

  oci = {
    foundation = {
      oke_node_ocpus      = 4
      oke_node_memory_gbs = 32
      oke_node_count      = 3
    }
    data = {
      psql_instance_count = 2
      psql_ocpu_count     = 4
      psql_memory_gbs     = 32
    }
  }
}
