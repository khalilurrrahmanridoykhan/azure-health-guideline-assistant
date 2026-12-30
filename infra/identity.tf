# The app's own identity: no API key, no stored password - just this,
# granted exactly the two things it needs (build brief section 11).
resource "azurerm_user_assigned_identity" "app" {
  name                = "${var.project_name}-app"
  location            = var.location
  resource_group_name = data.azurerm_resource_group.existing.name
}

resource "azurerm_role_assignment" "app_openai_user" {
  scope                = data.azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

# The owner's own account gets the same role, for local development
# against the same Foundry deployments (build brief section 11).
resource "azurerm_role_assignment" "owner_openai_user" {
  scope                = data.azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = var.owner_object_id
}

# A separate identity for GitHub Actions, trusted only for this
# repository's main branch (OIDC federated credential - no stored cloud
# secret in GitHub; build brief section 11/12).
resource "azurerm_user_assigned_identity" "github_deploy" {
  name                = "${var.project_name}-github-deploy"
  location            = var.location
  resource_group_name = data.azurerm_resource_group.existing.name
}

resource "azurerm_federated_identity_credential" "github_main" {
  name                      = "${var.project_name}-github-main"
  user_assigned_identity_id = azurerm_user_assigned_identity.github_deploy.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = "repo:${var.github_repository}:ref:refs/heads/main"
}

# Least rights needed to update the Container App's image - scoped to
# that one resource, not the resource group (build brief section 11).
resource "azurerm_role_assignment" "github_deploy_container_app" {
  scope                = azurerm_container_app.app.id
  role_definition_name = "Container Apps Contributor"
  principal_id         = azurerm_user_assigned_identity.github_deploy.principal_id
}

# Only used by the manual evaluation workflow (build brief section 12),
# which calls the same chat/embedding deployments the app does.
resource "azurerm_role_assignment" "github_deploy_openai_user" {
  scope                = data.azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.github_deploy.principal_id
}
