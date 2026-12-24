# T1 — Small Utility Infrastructure Profile (< 250K meters · Municipal / Co-op / Sandbox)
locals {
  tier_name = "t1-small"

  aws = {
    foundation = {
      eks_node_instance_types = ["m7i.large"]
      eks_node_desired_size   = 2
      eks_node_min_size       = 2
      eks_node_max_size       = 4
    }
    data = {
      postgres_instance_class = "db.r6g.large"
    }
  }

  azure = {
    foundation = {}
    data = {
      postgres_sku_name = "GP_Standard_D2ds_v5"
    }
  }

  gcp = {
    foundation = {
      gke_node_machine_type = "e2-standard-4"
    }
    data = {}
  }

  oci = {
    foundation = {
      oke_node_ocpus      = 2
      oke_node_memory_gbs = 16
      oke_node_count      = 2
    }
    data = {
      psql_instance_count = 2
      psql_ocpu_count     = 2
      psql_memory_gbs     = 16
    }
  }
}
