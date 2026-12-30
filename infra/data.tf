data "azurerm_client_config" "current" {}

# Read as existing data, never created or destroyed by this config
# (build brief section 11).
data "azurerm_resource_group" "existing" {
  name = var.existing_resource_group_name
}

data "azurerm_cognitive_account" "foundry" {
  name                = var.existing_foundry_account_name
  resource_group_name = data.azurerm_resource_group.existing.name
}
