# Consumption only (no workload_profile block = classic Consumption
# environment, not the newer workload-profile model) - build brief section 11.
resource "azurerm_container_app_environment" "main" {
  name                       = "${var.project_name}-env"
  location                   = var.location
  resource_group_name        = data.azurerm_resource_group.existing.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  logs_destination           = "log-analytics"
}

resource "azurerm_container_app" "app" {
  name                         = "${var.project_name}-app"
  resource_group_name          = data.azurerm_resource_group.existing.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  template {
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "app"
      image  = var.app_image
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "AZURE_OPENAI_BASE_URL"
        value = "https://${data.azurerm_cognitive_account.foundry.name}.cognitiveservices.azure.com/openai/v1/"
      }
      env {
        name  = "AZURE_TOKEN_SCOPE"
        value = "https://ai.azure.com/.default"
      }
      env {
        name  = "CHAT_DEPLOYMENT"
        value = "gpt-4.1-mini"
      }
      env {
        name  = "EMBEDDING_DEPLOYMENT"
        value = "text-embedding-3-small"
      }
      env {
        name  = "DATABASE_HOST"
        value = azurerm_postgresql_flexible_server.main.fqdn
      }
      env {
        name  = "DATABASE_PORT"
        value = "5432"
      }
      env {
        name  = "DATABASE_NAME"
        value = "health_assistant"
      }
      env {
        # The non-admin AAD role backend/scripts/grant_app_role.py creates
        # for this identity - never the AAD admin. DATABASE_PASSWORD is
        # deliberately not set: its absence is what makes backend/app/db.py
        # fetch an Entra ID token instead (Entra-only login, no stored
        # password - build brief rule 1).
        name  = "DATABASE_USER"
        value = azurerm_user_assigned_identity.app.name
      }
      env {
        # Disambiguates which of the app's identities DefaultAzureCredential
        # should use as the managed identity.
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.app.client_id
      }
      env {
        # Turns on backend/app/telemetry.py - never set locally or in CI,
        # where it's a no-op (build brief section 13).
        name  = "APPLICATIONINSIGHTS_CONNECTION_STRING"
        value = azurerm_application_insights.main.connection_string
      }
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  lifecycle {
    # GitHub Actions updates the image after each push to main (build
    # brief section 11) - Terraform never fights that.
    ignore_changes = [template[0].container[0].image]
  }
}
