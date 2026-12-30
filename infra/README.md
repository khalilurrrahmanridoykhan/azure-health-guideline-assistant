# Infrastructure (Terraform)

Creates exactly the resources in build brief section 11: PostgreSQL
Flexible Server (Burstable B1ms, Entra-only login), a Container Apps
environment + app (Consumption, scale to zero), managed identities for
the app and for GitHub Actions, and low-cap monitoring.

**Reads as existing, never creates or destroys:** the `rg-health-assistant`
resource group and the `ridoy-health-foundry-jp` Azure AI Foundry account
(`data.tf`).

## One-time setup (you run this, not an agent)

1. Create the state storage container - the one piece Terraform can't
   create for itself:

   ```
   STATE_STORAGE_ACCOUNT=<pick a globally-unique name> ./bootstrap-state.sh
   ```

2. Copy `terraform.tfvars.example` to `terraform.tfvars` and fill in your
   own `owner_object_id`, `owner_principal_name`, and `github_repository`.
   This file is gitignored - it holds account identifiers, not secrets,
   but still shouldn't be committed.

3. Initialize with the backend values `bootstrap-state.sh` printed:

   ```
   terraform init \
     -backend-config="resource_group_name=rg-health-assistant" \
     -backend-config="storage_account_name=<the name you picked>"
   ```

## Reviewing a plan

```
terraform fmt -check
terraform validate
terraform plan
```

Read the plan before doing anything else. It should show only the
resources in build brief section 11, and the PostgreSQL SKU should read
`B_Standard_B1ms` - if either isn't true, stop and find out why before
going further.

## Applying

**`terraform apply` is never run automatically - only you run it, after
reading the plan.** There is deliberately no script or CI job that calls
`apply` for you.

After `apply` succeeds, the firewall only allows Azure services through
(the Container App), not your own machine - so to run the two steps
below, first let yourself in temporarily:

```
MY_IP=$(curl -s ifconfig.me)
az postgres flexible-server firewall-rule create \
  --resource-group rg-health-assistant \
  --name "$(terraform output -raw postgres_fqdn | cut -d. -f1)" \
  --rule-name AllowMyIPTemporary \
  --start-ip-address "$MY_IP" --end-ip-address "$MY_IP"
```

Remove that rule again once the two steps below are done - it isn't part
of the Terraform config, so it won't silently come back.

Manual steps finish the database setup (none has a Terraform resource -
they're SQL, run as the AAD admin):

1. Run the Alembic migrations against the new server (creates the schema
   and the `vector` extension).
2. Create the app's non-admin database role:

   ```
   python -m backend.scripts.grant_app_role \
     --host "$(terraform output -raw postgres_fqdn)" \
     --app-identity-name "$(terraform output -raw app_identity_name)"
   ```

3. Only if you intend to use the manual evaluation workflow
   (`.github/workflows/evaluation.yml`), do the same for the GitHub
   deploy identity:

   ```
   python -m backend.scripts.grant_app_role \
     --host "$(terraform output -raw postgres_fqdn)" \
     --app-identity-name health-assistant-github-deploy
   ```

   That workflow also needs GitHub's runners let through the firewall -
   unlike the app, their IP ranges are broad and change, so there's no
   equivalent of the "Azure services" rule for them. Open it only
   around a run, with GitHub's documented runner ranges, and remove it
   after (see `decisions.md`); this is the one deliberate exception to
   "Azure services only" in build brief section 11, and only matters if
   you actually use that workflow.

Then set these as GitHub Actions repository **variables** (Settings ->
Secrets and variables -> Actions -> Variables - not secrets, since none
of this is sensitive):

- `AZURE_CLIENT_ID` = `terraform output -raw github_deploy_client_id`
- `AZURE_TENANT_ID` = `terraform output -raw github_deploy_tenant_id`
- `AZURE_SUBSCRIPTION_ID` = `terraform output -raw github_deploy_subscription_id`
- `CONTAINER_APP_NAME` = `terraform output -raw container_app_name`
- `RESOURCE_GROUP` = `terraform output -raw resource_group_name`
- `DATABASE_HOST` = `terraform output -raw postgres_fqdn` (evaluation workflow only)
- `AZURE_OPENAI_BASE_URL` = the same value as in `.env` (evaluation workflow only)

## Trade-offs recorded in `../decisions.md`

- Database network access (Azure-services-allowed firewall rule vs. a
  private network).
- The container image being a public GHCR package rather than using a
  registry credential.
