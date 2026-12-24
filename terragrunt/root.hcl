# Root Terragrunt configuration for Integrena Cells (dedicated single-tenant or multi-tenant shared pools)
# Always executes OpenTofu ('tofu') with strictly isolated per-layer remote state
# (L1 'foundation' vs L2 'data') and cloud-accurate single-taxonomy tag/label injection.

terraform_binary = "tofu"

locals {
  env_vars       = read_terragrunt_config(find_in_parent_folders("env.hcl"))
  cell_id        = local.env_vars.locals.cell_id
  tenancy_mode   = lookup(local.env_vars.locals, "tenancy_mode", "dedicated")
  env            = local.env_vars.locals.env
  tier           = local.env_vars.locals.tier
  cloud          = local.env_vars.locals.cloud
  region         = local.env_vars.locals.region
  layer          = basename(get_terragrunt_dir())
  state_endpoint = lookup(local.env_vars.locals, "state_endpoint", null)
  tier_config    = read_terragrunt_config("${get_repo_root()}/terragrunt/profiles/${local.tier}.hcl")

  # Matches providers/aws/{foundation,data}/locals.tf 1:1 (zero duplicate FinOps tag taxonomy).
  aws_tags = {
    "integrena.io/cell-id"      = local.cell_id
    "integrena.io/tenancy-mode" = local.tenancy_mode
    "integrena.io/env"          = local.env
    "integrena.io/tier"         = local.tier
    "integrena.io/layer"        = local.layer
    "integrena.io/managed-by"   = "opentofu-terragrunt"
  }

  # Matches providers/{azure,gcp,oci}/{foundation,data} 1:1 (GCP labels forbid ':' and '.').
  underscore_tags = {
    integrena_cell_id      = local.cell_id
    integrena_tenancy_mode = local.tenancy_mode
    integrena_env          = local.env
    integrena_tier         = local.tier
    integrena_layer        = local.layer
    integrena_managed_by   = "opentofu-terragrunt"
  }

  cloud_tag_inputs = (
    local.cloud == "aws" ? { tags = local.aws_tags } :
    local.cloud == "azure" ? { tags = local.underscore_tags } :
    local.cloud == "oci" ? { freeform_tags = local.underscore_tags } :
    local.cloud == "gcp" ? { labels = local.underscore_tags } :
    {}
  )

  tier_layer_inputs = lookup(lookup(local.tier_config.locals, local.cloud, {}), local.layer, {})
}

remote_state {
  backend = "s3"
  generate = {
    path      = "backend.generated.tf"
    if_exists = "overwrite_terragrunt"
  }
  config = merge(
    {
      bucket       = "${local.cell_id}-integrena-tfstate-${local.env}"
      key          = "${local.cell_id}/${local.env}/${path_relative_to_include()}/terraform.tfstate"
      region       = local.region
      encrypt      = true
      use_lockfile = true
    },
    local.state_endpoint != null ? {
      endpoints                   = { s3 = local.state_endpoint }
      skip_credentials_validation = true
      skip_region_validation      = true
      skip_requesting_account_id  = true
      use_path_style              = true
    } : {}
  )
}

inputs = merge(
  {
    cell_id      = local.cell_id
    tenancy_mode = local.tenancy_mode
    env          = local.env
  },
  local.cloud_tag_inputs,
  local.tier_layer_inputs
)
