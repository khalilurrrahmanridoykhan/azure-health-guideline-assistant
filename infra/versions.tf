terraform {
  required_version = ">= 1.17.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.5"
    }
  }

  # State lives in an Azure Storage container with Entra-only login (no
  # account key) - the owner creates it once with infra/bootstrap-state.sh,
  # then passes its name in with -backend-config (see infra/README.md).
  # Values are intentionally not filled in here: this is a partial
  # configuration, never a place to put the state storage account name
  # in a way that could drift from what bootstrap-state.sh actually creates.
  backend "azurerm" {
    use_azuread_auth = true
    container_name   = "tfstate"
    key              = "health-assistant.tfstate"
  }
}

provider "azurerm" {
  features {}
}
