# -----------------------------------------------------------------------------
# L1 Foundation — Private VCN, NAT/Service Gateways, Security Lists, NSGs & Flow Logs
# -----------------------------------------------------------------------------
resource "oci_core_vcn" "cell" {
  compartment_id = var.compartment_id
  cidr_blocks    = [var.vcn_cidr]
  display_name   = "${local.name_prefix}-vcn"
  dns_label      = local.dns_label
  freeform_tags  = local.common_tags
}

resource "oci_core_nat_gateway" "cell" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-natgw"
  freeform_tags  = local.common_tags
}

resource "oci_core_service_gateway" "cell" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-sgw"

  services {
    service_id = data.oci_core_services.all_oci_services.services[0].id
  }

  freeform_tags = local.common_tags
}

# App tier: outbound private updates via NAT Gateway + OCI Services via Service Gateway.
resource "oci_core_route_table" "private_app" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-private-app-rt"

  route_rules {
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    network_entity_id = oci_core_nat_gateway.cell.id
  }

  route_rules {
    destination       = data.oci_core_services.all_oci_services.services[0].cidr_block
    destination_type  = "SERVICE_CIDR_BLOCK"
    network_entity_id = oci_core_service_gateway.cell.id
  }

  freeform_tags = local.common_tags
}

# Data tier: strictly NO NAT Gateway / NO internet egress (Service Gateway only).
resource "oci_core_route_table" "private_data" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-private-data-rt"

  route_rules {
    destination       = data.oci_core_services.all_oci_services.services[0].cidr_block
    destination_type  = "SERVICE_CIDR_BLOCK"
    network_entity_id = oci_core_service_gateway.cell.id
  }

  freeform_tags = local.common_tags
}

# Explicit empty-ingress Security List (replaces OCI default list that opens SSH 22 from 0.0.0.0/0).
resource "oci_core_security_list" "private_deny_default" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-deny-default-sl"
  freeform_tags  = local.common_tags
}

resource "oci_core_subnet" "oke_endpoint" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.cell.id
  cidr_block                 = var.oke_endpoint_subnet_cidr
  display_name               = "${local.name_prefix}-oke-ep-subnet"
  dns_label                  = "okeep"
  prohibit_public_ip_on_vnic = true
  prohibit_internet_ingress  = true
  route_table_id             = oci_core_route_table.private_data.id
  security_list_ids          = [oci_core_security_list.private_deny_default.id]
  freeform_tags              = local.common_tags
}

resource "oci_core_subnet" "private_app" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.cell.id
  cidr_block                 = var.private_app_subnet_cidr
  display_name               = "${local.name_prefix}-app-subnet"
  dns_label                  = "privapp"
  prohibit_public_ip_on_vnic = true
  prohibit_internet_ingress  = true
  route_table_id             = oci_core_route_table.private_app.id
  security_list_ids          = [oci_core_security_list.private_deny_default.id]
  freeform_tags              = local.common_tags
}

resource "oci_core_subnet" "private_pods" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.cell.id
  cidr_block                 = var.private_pods_subnet_cidr
  display_name               = "${local.name_prefix}-pods-subnet"
  dns_label                  = "privpods"
  prohibit_public_ip_on_vnic = true
  prohibit_internet_ingress  = true
  route_table_id             = oci_core_route_table.private_app.id
  security_list_ids          = [oci_core_security_list.private_deny_default.id]
  freeform_tags              = local.common_tags
}

resource "oci_core_subnet" "private_data" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.cell.id
  cidr_block                 = var.private_data_subnet_cidr
  display_name               = "${local.name_prefix}-data-subnet"
  dns_label                  = "privdata"
  prohibit_public_ip_on_vnic = true
  prohibit_internet_ingress  = true
  route_table_id             = oci_core_route_table.private_data.id
  security_list_ids          = [oci_core_security_list.private_deny_default.id]
  freeform_tags              = local.common_tags
}

# NSGs (explicit least-privilege ingress + scoped egress)
resource "oci_core_network_security_group" "oke_endpoint" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-oke-ep-nsg"
  freeform_tags  = local.common_tags
}

resource "oci_core_network_security_group_security_rule" "oke_api_from_vcn" {
  network_security_group_id = oci_core_network_security_group.oke_endpoint.id
  direction                 = "INGRESS"
  protocol                  = "6"
  stateless                 = false
  source                    = var.vcn_cidr
  source_type               = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 6443
      max = 6443
    }
  }
}

resource "oci_core_network_security_group" "oke_workers" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-oke-workers-nsg"
  freeform_tags  = local.common_tags
}

resource "oci_core_network_security_group_security_rule" "workers_egress_oke_api" {
  network_security_group_id = oci_core_network_security_group.oke_workers.id
  direction                 = "EGRESS"
  protocol                  = "6"
  stateless                 = false
  destination               = var.oke_endpoint_subnet_cidr
  destination_type          = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 6443
      max = 6443
    }
  }
}

resource "oci_core_network_security_group_security_rule" "workers_egress_data" {
  network_security_group_id = oci_core_network_security_group.oke_workers.id
  direction                 = "EGRESS"
  protocol                  = "6"
  stateless                 = false
  destination               = var.private_data_subnet_cidr
  destination_type          = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 5432
      max = 9092
    }
  }
}

resource "oci_core_network_security_group_security_rule" "workers_egress_services_https" {
  network_security_group_id = oci_core_network_security_group.oke_workers.id
  direction                 = "EGRESS"
  protocol                  = "6"
  stateless                 = false
  destination               = data.oci_core_services.all_oci_services.services[0].cidr_block
  destination_type          = "SERVICE_CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 443
      max = 443
    }
  }
}

resource "oci_core_network_security_group" "postgres" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-pg-nsg"
  freeform_tags  = local.common_tags
}

resource "oci_core_network_security_group_security_rule" "postgres_from_app" {
  network_security_group_id = oci_core_network_security_group.postgres.id
  direction                 = "INGRESS"
  protocol                  = "6"
  stateless                 = false
  source                    = var.private_app_subnet_cidr
  source_type               = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 5432
      max = 5432
    }
  }
}

resource "oci_core_network_security_group_security_rule" "postgres_from_pods" {
  network_security_group_id = oci_core_network_security_group.postgres.id
  direction                 = "INGRESS"
  protocol                  = "6"
  stateless                 = false
  source                    = var.private_pods_subnet_cidr
  source_type               = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 5432
      max = 5432
    }
  }
}

resource "oci_core_network_security_group" "streaming" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.cell.id
  display_name   = "${local.name_prefix}-streaming-nsg"
  freeform_tags  = local.common_tags
}

resource "oci_core_network_security_group_security_rule" "streaming_from_app" {
  network_security_group_id = oci_core_network_security_group.streaming.id
  direction                 = "INGRESS"
  protocol                  = "6"
  stateless                 = false
  source                    = var.private_app_subnet_cidr
  source_type               = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 9092
      max = 9092
    }
  }
}

resource "oci_core_network_security_group_security_rule" "streaming_from_pods" {
  network_security_group_id = oci_core_network_security_group.streaming.id
  direction                 = "INGRESS"
  protocol                  = "6"
  stateless                 = false
  source                    = var.private_pods_subnet_cidr
  source_type               = "CIDR_BLOCK"

  tcp_options {
    destination_port_range {
      min = 9092
      max = 9092
    }
  }
}

# VCN Flow Logs (network audit trail matching AWS VPC Flow Logs & GCP subnet log_config)
resource "oci_logging_log_group" "cell" {
  compartment_id = var.compartment_id
  display_name   = "${local.name_prefix}-logs"
  freeform_tags  = local.common_tags
}

resource "oci_logging_log" "vcn_flow" {
  display_name       = "${local.name_prefix}-vcn-flow"
  log_group_id       = oci_logging_log_group.cell.id
  log_type           = "SERVICE"
  is_enabled         = true
  retention_duration = 90

  configuration {
    compartment_id = var.compartment_id
    source {
      source_type = "OCISERVICE"
      service     = "flowlogs"
      resource    = oci_core_vcn.cell.id
      category    = "all"
    }
  }

  freeform_tags = local.common_tags
}
