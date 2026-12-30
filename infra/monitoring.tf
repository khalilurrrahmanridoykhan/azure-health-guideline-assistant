# Low daily cap, since this is a demo project (build brief section 11/13).
resource "azurerm_log_analytics_workspace" "main" {
  name                = "${var.project_name}-logs"
  location            = var.location
  resource_group_name = data.azurerm_resource_group.existing.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = var.log_analytics_daily_quota_gb
}

resource "azurerm_application_insights" "main" {
  name                 = "${var.project_name}-insights"
  location             = var.location
  resource_group_name  = data.azurerm_resource_group.existing.name
  application_type     = "web"
  workspace_id         = azurerm_log_analytics_workspace.main.id
  retention_in_days    = 30
  daily_data_cap_in_gb = var.log_analytics_daily_quota_gb
}
