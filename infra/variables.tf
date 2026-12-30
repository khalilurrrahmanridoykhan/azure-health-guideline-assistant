variable "location" {
  description = "Azure region for resources this config creates. The existing Foundry resource and resource group are in japaneast; keep new resources there unless B1ms is refused (build brief section 11), then use eastasia."
  type        = string
  default     = "japaneast"
}

variable "existing_resource_group_name" {
  description = "Read as existing data, never created or destroyed here (build brief section 11)."
  type        = string
  default     = "rg-health-assistant"
}

variable "existing_foundry_account_name" {
  description = "The existing Azure AI Foundry (Cognitive Services) account, read as existing data."
  type        = string
  default     = "ridoy-health-foundry-jp"
}

variable "project_name" {
  description = "Short name used as a prefix for resources this config creates."
  type        = string
  default     = "health-assistant"
}

variable "owner_object_id" {
  description = "The owner's own Entra object id - becomes the PostgreSQL AAD admin and gets the OpenAI User role for local development (build brief section 11). Not committed: set in a local terraform.tfvars (gitignored)."
  type        = string
}

variable "owner_principal_name" {
  description = "The owner's own Entra user principal name (UPN/email), required alongside owner_object_id for the PostgreSQL AAD administrator resource."
  type        = string
}

variable "github_repository" {
  description = "GitHub \"owner/repo\" this deploy identity trusts - scoped to its main branch only (build brief section 11)."
  type        = string
}

variable "app_image" {
  description = "The container image to deploy, e.g. ghcr.io/owner/repo:sha-xxxxxxx. A placeholder on first apply; Terraform then ignores changes to it (GitHub Actions updates it instead - build brief section 11)."
  type        = string
  default     = "ghcr.io/khalilurrrahmanridoykhan/azure-health-guideline-assistant:initial"
}

variable "log_analytics_daily_quota_gb" {
  description = "Low daily ingestion cap for Log Analytics, to bound cost (build brief section 11)."
  type        = number
  default     = 1
}
