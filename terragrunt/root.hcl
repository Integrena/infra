# Root Terragrunt configuration for Integrena Single-Tenant Utility Cells
# Always executes OpenTofu ('tofu') with strictly isolated per-layer remote state
# (L1 'foundation' vs L2 'data') and cloud-accurate tag/label injection.

terraform_binary = "tofu"

locals {
  env_vars       = read_terragrunt_config(find_in_parent_folders("env.hcl"))
  utility_id     = local.env_vars.locals.utility_id
  env            = local.env_vars.locals.env
  tier           = local.env_vars.locals.tier
  cloud          = local.env_vars.locals.cloud
  region         = local.env_vars.locals.region
  layer          = basename(get_terragrunt_dir())
  state_endpoint = lookup(local.env_vars.locals, "state_endpoint", null)
  tier_config    = read_terragrunt_config("${get_repo_root()}/terragrunt/profiles/${local.tier}.hcl")

  common_tags = {
    "integrena:utility-id" = local.utility_id
    "integrena:env"        = local.env
    "integrena:tier"       = local.tier
    "integrena:layer"      = local.layer
    "integrena:managed-by" = "opentofu-terragrunt"
  }

  # GCP labels forbid ':' characters; use lowercase underscore keys.
  gcp_labels = {
    integrena_utility_id = local.utility_id
    integrena_env        = local.env
    integrena_tier       = local.tier
    integrena_layer      = local.layer
    integrena_managed_by = "opentofu-terragrunt"
  }

  cloud_tag_inputs = (
    local.cloud == "oci" ? { freeform_tags = local.common_tags } :
    local.cloud == "gcp" ? { labels = local.gcp_labels } :
    local.cloud == "onprem" ? {} :
    { tags = local.common_tags }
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
      bucket       = "${local.utility_id}-integrena-tfstate-${local.env}"
      key          = "${local.utility_id}/${local.env}/${path_relative_to_include()}/terraform.tfstate"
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
    utility_id = local.utility_id
    env        = local.env
  },
  local.cloud_tag_inputs,
  local.tier_layer_inputs
)
