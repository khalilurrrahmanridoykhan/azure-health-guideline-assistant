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
  description = "GitHub \"owner/repo\" this deploy identity trusts - scoped to its main branch only (build brief section 11). If either the owner or the repo has ever been renamed, GitHub's OIDC subject claim appends their immutable database IDs (\"owner@owner_id/repo@repo_id\") instead of the plain form - check azure/login's own job log on a failed run (\"Federated token details\" / \"subject claim\") or `gh api repos/<owner>/<repo> --jq '{owner_id: .owner.id, repo_id: .id}'`, and use that exact string here if so."
  type        = string
}

variable "app_image" {
  description = "The container image to deploy, e.g. ghcr.io/owner/repo:sha-xxxxxxx. No default: that tag has to actually exist and be pullable (public GHCR package) before the first apply, so the owner must pass a real one with -var. Terraform ignores changes to it after that - GitHub Actions updates it instead (build brief section 11)."
  type        = string
}

variable "owner_openai_role_assignment_id" {
  description = "Full resource ID of the 'Cognitive Services OpenAI User' role assignment the owner already created by hand on the Foundry account, from `az role assignment list`. Leave blank on a subscription where it doesn't exist yet; set it (in terraform.tfvars, never committed) to let Terraform import and manage the existing assignment instead of failing with 'already exists'."
  type        = string
  default     = ""
}

variable "log_analytics_daily_quota_gb" {
  description = "Low daily ingestion cap for Log Analytics, to bound cost (build brief section 11)."
  type        = number
  default     = 1
}
