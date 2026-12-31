# Fix before `terraform apply`

Give this file to the coding agent. It comes from reading the repository at commit `bafb95b`. Nothing here was tested against live Azure, so confirm each item in the code first and say so if one is wrong.

All rules in `HEALTH_ASSISTANT_BUILD.md` still apply: no secrets, and only the owner runs commands that create or delete Azure resources. That includes `bootstrap-state.sh`, which creates a storage account and a role assignment.

## Part A: these will break the first deployment

**A1. The application database is never created.**
The app connects to `health_assistant`, but `infra/` has no `azurerm_postgresql_flexible_server_database`. Add it (UTF8). The plan count changes; update any text that says 15.

**A2. The owner's role assignment already exists.**
The owner created `Cognitive Services OpenAI User` on `ridoy-health-foundry-jp` by hand on 30 December. `azurerm_role_assignment.owner_openai_user` will fail with "already exists". Use an `import` block for the existing assignment, reading its ID with `az role assignment list`. Keep the ID out of the public repository.

**A3. The first image does not exist.**
`app_image` defaults to the tag `:initial`, which no workflow builds. The deploy workflow also fails after pushing the image, because the Azure variables are not set yet.
- Split `deploy.yml` into a `build` job and a `deploy` job.
- Run `deploy` only when `vars.AZURE_CLIENT_ID` is not empty.
- Run the rollback only if a previous image was recorded and the update step was reached.
- Remove the default for `app_image`, so the owner must pass a real `sha-...` tag.
- Document that the owner makes the GHCR package public before `apply`. Check it with an anonymous `docker manifest inspect`.

**A4. Migrations cannot reach Azure.**
`migrations/env.py` puts `database_password` in the URL. With no password it becomes the text `None`; it never asks for an Entra token. Running from `backend/` also misses the root `.env`.
- Make Alembic use the same connection function as the app.
- Build connection strings with `psycopg.conninfo.make_conninfo`, so names containing `#` or `@` are safe.
- Always run it from the repository root: `alembic -c backend/alembic.ini upgrade head`. Correct both READMEs.

**A5. `grant_app_role.py` will fail to log in.**
- It passes no `user`, so libpq uses the Mac user name, not the Entra admin. Add a required `--admin-user`.
- `pgaadauth_create_principal` must run in the built-in `postgres` database. Then connect to `health_assistant` for the grants.
- It is not safe to run twice as written. Check `pg_roles` first.
- Give the app only what it uses: `SELECT` on `documents` and `chunks`; `SELECT, INSERT, UPDATE` on `daily_usage`. No `DELETE`.

**A6. The owner's Entra name must be exact.**
The owner signs in with a Gmail account, so the user principal name probably contains `#EXT#`. Compare `owner_principal_name` in `terraform.tfvars` with `az ad signed-in-user show --query userPrincipalName -o tsv`.

**A7. The guideline is never loaded into Azure.**
No step runs ingestion against the new database. Without it, every question returns `not_found` and the map returns 404. Add the step to `infra/README.md`.

## Part B: these work wrongly after deployment

**B1. Monitoring is empty.** Application Insights is created but the app never sends anything. Pass the connection string to the container, add Azure Monitor OpenTelemetry, and record request count, latency, tokens, `answered` or `not_found`, dropped claims and errors. Never record question text, answers or IP addresses.

**B2. All visitors share one rate limit.** Behind Container Apps, `request.client.host` is the proxy's address. Read the client address that the ingress adds to `X-Forwarded-For`, and do not trust values the visitor supplied. Add a test with a forged header.

**B3. GitHub's rights may be too narrow.** Updating an app that has a user-assigned identity can need permission to use that identity. Check the current documentation and give the smallest extra right needed.

**B4. Check before apply.** Confirm that B1ms PostgreSQL is offered to this subscription in `japaneast`, and that the providers `Microsoft.App`, `Microsoft.DBforPostgreSQL`, `Microsoft.OperationalInsights`, `Microsoft.Insights` and `Microsoft.ManagedIdentity` are registered. `terraform plan` may not catch either problem.

**STOP.** Show the diff, the test results and a fresh plan.

## Part C: the owner runs the deployment

Write these as exact commands in `infra/README.md`, all from the repository root:

1. Push, wait for the image, make the GHCR package public.
2. Run `bootstrap-state.sh`, then the `terraform init` it prints.
3. `terraform plan` with the real image tag, saved with `-out`. Read it. Apply that saved plan.
4. Allow the owner's IP in the database firewall temporarily.
5. In the same terminal, point the tools at Azure. An empty password makes them use Entra:

```
export DATABASE_HOST="$(terraform -chdir=infra output -raw postgres_fqdn)"
export DATABASE_PORT=5432
export DATABASE_USER="$(az ad signed-in-user show --query userPrincipalName -o tsv)"
export DATABASE_PASSWORD=
```

6. Migrate, ingest the PDF, then create the app role.
7. Remove the temporary firewall rule. Unset the four variables.
8. Set the GitHub variables and run the deploy workflow.
9. Check: `/api/ready` works; the map shows 494 pages; one dosing question cites page 176; one unrelated question returns `not_found`; Application Insights shows the requests; replicas return to 0.

Verify the `az postgres flexible-server firewall-rule` arguments with `--help`; they differ between CLI versions.

## Part D: answer quality

Answer correctness is 58.8% on the held-out questions. Do this before the video.

**D1. Stop asking the model to copy quotes.** It corrupts characters such as µ and ≥. Number the sentences and table rows in each passage. Have the model return `chunk_id` and those numbers, and let the code take the exact quote from the database. Keep rejecting invalid IDs.

**D2. Keep table rows apart.** `_split_prose` uses `text.split()`, which joins every line into one. The dosing tables lose their rows even though the extractor kept them. Preserve line breaks, never split a row, and repeat the header if a table spans chunks. Ingest again.

**D3. Ask for complete answers.** The prompt should require every dose, frequency, duration and condition that the passages give for the question.

**D4. Reduce variation.** Set `CHAT_TEMPERATURE=0` for this model and check it reaches Azure too.

**D5. Check numbers.** Drop or flag a claim if a number in its text does not appear in its quote.

## Part E: the published evaluation

**E1. Correct who did the review.** `eval/corrections.py`, `eval/rescore.py`, the saved result and the README say the page corrections came from "the owner's review" and were "checked by hand". The coding agent made them. Until the owner has checked all 20 entries, say they were found by an automated review of the run.

**E2. Show both scores.** On the held-out 25 questions, the first run scored 76.5% for retrieval and 53.3% for citations; both became 100% after the correction. The README quotes 83% for retrieval, which is the figure for all 50. Show before and after for the same split, in the README and on the About page.

**E3. Describe q33 accurately.** The guideline's own sentence says "6–30 mg/kg bw per day" for artesunate. The model copied it but left out the target dose of 4 (2–10) mg/kg per day. Say that.

**E4. Use fresh questions.** The held-out questions have now been studied closely, so they no longer measure unseen performance. Add 20 new questions, checked by the owner against the PDF before any run. Search the whole document for every page that supports each answer first. Report that score as the headline.

Tell the owner the expected number of model calls before running the evaluation again.

## First message for the coding agent

> Read FIX_BEFORE_APPLY.md. Check each item in Parts A and B against the code and tell me if any is wrong. Then fix A and B only, run all tests, and show me the diff and a fresh `terraform plan`. Do not create anything in Azure and do not push until I say so.
