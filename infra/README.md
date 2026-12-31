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

   If you already granted yourself `Cognitive Services OpenAI User` on
   the Foundry account by hand (outside Terraform), also set
   `owner_openai_role_assignment_id` to that assignment's resource ID, or
   `apply` will fail with "already exists":

   ```
   az role assignment list \
     --assignee "$(az ad signed-in-user show --query id -o tsv)" \
     --scope "$(az cognitiveservices account show \
       --name ridoy-health-foundry-jp --resource-group rg-health-assistant --query id -o tsv)" \
     --query "[?roleDefinitionName=='Cognitive Services OpenAI User'].id | [0]" -o tsv
   ```

   Leave it blank if no such assignment exists yet - Terraform will just
   create it normally.

3. Initialize with the backend values `bootstrap-state.sh` printed:

   ```
   terraform init \
     -backend-config="resource_group_name=rg-health-assistant" \
     -backend-config="storage_account_name=<the name you picked>"
   ```

## Before the first plan or apply

`app_image` has no default on purpose - pushing `main` once (via GitHub
Actions' `build` job in `.github/workflows/deploy.yml`) builds and
pushes a real `sha-<commit>` tag to GHCR before any Azure resource
exists. Before using that tag:

1. Make the GHCR package public (the workflow's "Make the package
   public" step is best-effort - it may not have the rights to do this,
   in which case set it by hand once in the package's GitHub settings).
2. Confirm it's actually pullable anonymously - `docker manifest inspect`
   needs no login, so a success here means Container Apps will be able
   to pull it too:

   ```
   docker manifest inspect ghcr.io/<owner>/<repo>:sha-<commit>
   ```

Then pass that tag explicitly - there's no fallback:

```
APP_IMAGE=ghcr.io/<owner>/<repo>:sha-<commit>
```

## Reviewing a plan

```
terraform fmt -check
terraform validate
terraform plan -var="app_image=$APP_IMAGE"
```

Read the plan before doing anything else. It should show only the
resources in build brief section 11, and the PostgreSQL SKU should read
`B_Standard_B1ms` - if either isn't true, stop and find out why before
going further. Also confirm the resource providers this subscription
needs are registered - `terraform plan` does not check this, and a
provider that is `NotRegistered` will fail `apply`, not `plan`:

```
for p in Microsoft.App Microsoft.DBforPostgreSQL Microsoft.OperationalInsights \
         Microsoft.Insights Microsoft.ManagedIdentity; do
  az provider show -n "$p" --query "{provider:namespace,state:registrationState}" -o tsv
done
```

Register anything that isn't `Registered` (`az provider register -n <name>` - this
only registers a feature on the subscription, it does not create any
billable resource, but it's still an Azure-changing command and only you
run it) and wait for it to finish before applying.

## Applying

**`terraform apply` is never run automatically - only you run it, after
reading the plan.** There is deliberately no script or CI job that calls
`apply` for you.

```
terraform apply -var="app_image=$APP_IMAGE"
```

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
they're SQL, run as the AAD admin). Steps 1 and 3 run from the
repository root, not from `infra/` - `alembic.ini`'s paths and the app's
`.env` are both resolved relative to the repo root. Capture the two
Terraform outputs they need before leaving `infra/`:

```
PG_HOST=$(terraform output -raw postgres_fqdn)
APP_IDENTITY=$(terraform output -raw app_identity_name)
ADMIN_USER=$(az ad signed-in-user show --query userPrincipalName -o tsv)
cd ..
```

1. Run the Alembic migrations against the new server (creates the schema
   and the `vector` extension). `DATABASE_PASSWORD=""` forces the Entra
   ID token path in `backend/app/db.py` (a local-dev `.env` may otherwise
   set a docker-compose password that's wrong for Azure):

   ```
   DATABASE_HOST="$PG_HOST" DATABASE_PORT=5432 DATABASE_NAME=health_assistant \
   DATABASE_USER="$ADMIN_USER" DATABASE_PASSWORD="" \
     alembic -c backend/alembic.ini upgrade head
   ```

2. Create the app's non-admin database role:

   ```
   python -m backend.scripts.grant_app_role \
     --host "$PG_HOST" --app-identity-name "$APP_IDENTITY" --admin-user "$ADMIN_USER"
   ```

3. Load the guideline into the new database - without this, every
   question returns `not_found` and the document map returns 404 (same
   environment as step 1; never commit the PDF):

   ```
   DATABASE_HOST="$PG_HOST" DATABASE_PORT=5432 DATABASE_NAME=health_assistant \
   DATABASE_USER="$ADMIN_USER" DATABASE_PASSWORD="" \
     python -m backend.ingest --pdf /path/to/who-malaria-guideline.pdf
   ```

4. Only if you intend to use the manual evaluation workflow
   (`.github/workflows/evaluation.yml`), do the same for the GitHub
   deploy identity:

   ```
   python -m backend.scripts.grant_app_role \
     --host "$PG_HOST" --app-identity-name health-assistant-github-deploy --admin-user "$ADMIN_USER"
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
