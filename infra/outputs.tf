output "app_url" {
  value = "https://${azurerm_container_app.app.ingress[0].fqdn}"
}

output "postgres_fqdn" {
  value = azurerm_postgresql_flexible_server.main.fqdn
}

output "app_identity_name" {
  description = "Pass this to backend/scripts/grant_app_role.py as --app-identity-name."
  value       = azurerm_user_assigned_identity.app.name
}

output "github_deploy_client_id" {
  description = "Set as the AZURE_CLIENT_ID GitHub Actions variable for OIDC login."
  value       = azurerm_user_assigned_identity.github_deploy.client_id
}

output "github_deploy_tenant_id" {
  description = "Set as the AZURE_TENANT_ID GitHub Actions variable for OIDC login."
  value       = data.azurerm_client_config.current.tenant_id
}

output "github_deploy_subscription_id" {
  description = "Set as the AZURE_SUBSCRIPTION_ID GitHub Actions variable for OIDC login."
  value       = data.azurerm_client_config.current.subscription_id
}

output "container_app_name" {
  description = "Set as the CONTAINER_APP_NAME GitHub Actions variable."
  value       = azurerm_container_app.app.name
}

output "resource_group_name" {
  description = "Set as the RESOURCE_GROUP GitHub Actions variable."
  value       = data.azurerm_resource_group.existing.name
}
