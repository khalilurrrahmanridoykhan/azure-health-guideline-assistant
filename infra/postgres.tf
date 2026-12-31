# Burstable B1ms, 32 GB, auto-grow off, no HA, no geo-backup, Entra-only
# login - exactly build brief section 11's table. Validation fails the
# plan if sku_name or storage_mb ever drift from this.
resource "azurerm_postgresql_flexible_server" "main" {
  name                = "${var.project_name}-pg"
  location            = var.location
  resource_group_name = data.azurerm_resource_group.existing.name

  sku_name = "B_Standard_B1ms"
  version  = "16"

  storage_mb                    = 32768
  auto_grow_enabled             = false
  geo_redundant_backup_enabled  = false
  public_network_access_enabled = true # simple version: Azure services allowed through, TLS + Entra-only login - see decisions.md

  # No administrator_login/administrator_password: Entra-only, so there is
  # no password-based admin to create.
  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  lifecycle {
    # No zone is requested above, so Azure auto-assigns one on create and
    # then reports it back on every refresh - without this, Terraform
    # reads that as drift and tries to update it back to null every plan.
    ignore_changes = [zone]
  }
}

# The database the app actually connects to (DATABASE_NAME in
# container_apps.tf / grant_app_role.py's --dbname default). The server
# only auto-creates its own "postgres" database - this one needs its own
# resource.
resource "azurerm_postgresql_flexible_server_database" "health_assistant" {
  name      = "health_assistant"
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# The owner is the AAD administrator; the app connects as a separate,
# non-admin role created by backend/scripts/grant_app_role.py after apply
# (Terraform has no resource for creating that role inside the database).
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "owner" {
  server_name         = azurerm_postgresql_flexible_server.main.name
  resource_group_name = data.azurerm_resource_group.existing.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  object_id           = var.owner_object_id
  principal_name      = var.owner_principal_name
  principal_type      = "User"

  lifecycle {
    # Azure Postgres silently truncates a long AAD UPN (identifier-length
    # limit) and reports the truncated form back on every refresh. The
    # actual admin grant is keyed by object_id/tenant_id, not this string,
    # so without this, Terraform sees permanent drift and wants to destroy
    # and recreate the admin (to the same truncated result) on every plan.
    ignore_changes = [principal_name]
  }
}

# Allow the VECTOR extension so a later migration can `CREATE EXTENSION
# vector` (build brief section 11).
resource "azurerm_postgresql_flexible_server_configuration" "allow_vector" {
  name      = "azure.extensions"
  server_id = azurerm_postgresql_flexible_server.main.id
  value     = "VECTOR"
}

# The "simple version" named in build brief section 11: let Azure
# services (the Container App) reach the server over TLS with Entra-only
# login, rather than standing up a private network. 0.0.0.0/0.0.0.0 is
# Azure's documented sentinel for this rule, not a literal open CIDR - see
# ../decisions.md for the trade-off against a private network.
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_azure_services" {
  name             = "AllowAllAzureServices"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}
