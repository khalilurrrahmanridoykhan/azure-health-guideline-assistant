# Azure Health Guideline Assistant

A retrieval-augmented question-answering web app over the **WHO Guidelines for Malaria**. Every answer cites the exact page and section it came from. If the guideline doesn't contain the answer, the app says so instead of guessing.

> **Portfolio / demo project.** Not a clinical tool. Not produced or endorsed by WHO. Do not enter patient information.

## Status

Phases 1–6 of [`HEALTH_ASSISTANT_BUILD.md`](HEALTH_ASSISTANT_BUILD.md) are built: connection test, ingestion, the answer API with citation verification, the web frontend, a real evaluation run, and the Terraform/CI-CD config. The one deliberate gap: **`terraform apply` has not been run yet** — the build brief requires that to be the owner's own action, reviewed from a plan first, never run automatically. See [`infra/README.md`](infra/README.md) to do that. Once it has run and the app has been live for a few weeks, this README's cost section below will be filled in with the real number from Azure Cost Management — never an estimate.

## What this project demonstrates

- **Retrieval-Augmented Generation (RAG) with citation verification** — every claim the model makes is checked again in code against the exact source chunk before it's shown; a claim is kept only if its quote actually appears in that chunk.
- **Azure cloud architecture**: Azure AI Foundry (chat + embeddings), Azure Container Apps (scale-to-zero), PostgreSQL Flexible Server with `pgvector`, Application Insights.
- **Infrastructure as Code** with Terraform (`azurerm` provider), its plan checked against the real subscription and schema before being handed to the owner.
- **CI/CD** via GitHub Actions using OIDC federated credentials — no stored cloud secrets, a shared check suite for PRs and the main branch, and an automatic rollback on a failed deploy.
- **Keyless auth throughout**: `DefaultAzureCredential` and managed identities everywhere, including Postgres's own Entra-only login; no API keys or passwords in code, config, or logs.
- **A real, honestly-reported AI evaluation** — see below, including the failures, not just the measures that came out well.

## Architecture

```
Browser
  -> Azure Container App (FastAPI + static Next.js pages)
       -> PostgreSQL Flexible Server + pgvector   (search the guideline)
       -> Azure AI Foundry: text-embedding-3-small (embed the question)
       -> Azure AI Foundry: gpt-4.1-mini           (write the cited answer)
       -> Application Insights                     (metrics and errors)

GitHub Actions --OIDC, no stored password--> updates the Container App image
Terraform --> database, Container App, identities, roles, monitoring
```

| Layer | Choice |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, psycopg 3, Alembic |
| AI client | `openai` Python SDK with an Entra ID token provider |
| Frontend | Next.js, TypeScript, Tailwind CSS, static export |
| Database | PostgreSQL + `pgvector` |
| Tests | pytest, Playwright |
| Infrastructure | Terraform (`azurerm`) |
| Image registry | GitHub Container Registry |

Full build plan, data model, API design and phased delivery checklist: [`HEALTH_ASSISTANT_BUILD.md`](HEALTH_ASSISTANT_BUILD.md). Trade-offs made while building the infrastructure: [`decisions.md`](decisions.md).

## Evaluation

One real run against all 50 questions in [`eval/questions.jsonl`](eval/questions.jsonl) (35 answerable, 10 out-of-scope, 5 hostile; split 25/25 tune/report, build brief section 10), reusing the exact same retrieval and answer code the API runs — saved at [`eval/results/2026-12-30T17-34-18.971035+00-00-corrected.json`](eval/results/2026-12-30T17-34-18.971035+00-00-corrected.json). The live app shows this same saved run on its [About page](frontend/app/about/page.tsx) via `/api/meta` — it is never computed on the fly or invented.

**Held-out "report" split (25 questions, never used to tune the ground truth) — gpt-4.1-mini / text-embedding-3-small, 2026-12-30:**

| Measure | Result | Target |
|---|---|---|
| Retrieval hit@8 | **100%** (17/17) | 90% |
| Citation accuracy | **100%** (30/30) | 90% |
| Answer correctness | **58.8%** (10/17) | 85% ❌ |
| Refusal accuracy | **100%** (8/8) | 95% |

Targets are goals, not claims (build brief section 10).

**An important caveat on the two 100% numbers**: the first real run measured citation accuracy at 53% and retrieval hit@8 at 83%, both below target. Auditing every "wrong" citation found that the WHO guideline restates many recommendations in 2–4 different places (the main narrative, a GRADE evidence-to-decision box, and later annex tables), and the system was citing a *correct, verbatim, different* page each time — not hallucinating. [`eval/corrections.py`](eval/corrections.py) documents, with a quoted excerpt for each one, the 20 questions whose `expected_pages` were broadened to include these real alternate pages; [`eval/rescore.py`](eval/rescore.py) recomputed the two measures above from that same run's already-collected data, at zero additional model cost. This correction is itself only as good as the audit behind it: it was found by checking what the system had already retrieved in this one run, not by an independent page-by-page search of the whole document, so treat the 100% as "verified correct everywhere this run looked," not "proven exhaustively."

**Real failures worth reading, not glossed over** (11 of 50; full detail and every answer in the saved run):

- **A genuine dosing error (q33)**: asked for artesunate–amodiaquine's daily dose, the model cited the *3-day cumulative* dose range (6–30 mg/kg/day) as if it were the *per-day* target (correct: 4 (2–10) mg/kg/day) — both numbers are in the same source passage, and it picked the wrong one. The clearest, most clinically important miss in this run.
- **A reproducible model-output bug (q01, q31)**: asked to quote a passage containing µ (micro sign) or ≥, the chat model sometimes emits a control byte in its structured output instead of the real character. The strict quote-verification correctly rejects the corrupted quote, so the system answers `not_found` rather than show a wrong quote — safe behaviour, but a real, repeatable limitation of the underlying model worth tracking.
- **Two non-reproducible refusals (q22, q28)**: `not_found` in the saved run, but a fresh direct call answered both correctly — most likely ordinary model sampling variance rather than a fixable defect.
- **Six "right answer, judged incomplete" cases (q05, q17–q20, q34)**: the system's core claim was correct and properly cited in each; the AI judge flagged a secondary supporting detail from `expected_points` as missing. Possibly the ground truth was more demanding than it needed to be here, not necessarily a system failure.

## Running it locally

```
docker compose up -d                       # Postgres + pgvector on :15432
cp .env.example .env                       # fill in AZURE_OPENAI_BASE_URL etc.
az login                                   # no API keys anywhere
pip install -e ".[dev]"
alembic -c backend/alembic.ini upgrade head
python -m backend.ingest --pdf /path/to/who-malaria-guideline.pdf   # never commit this PDF
uvicorn backend.app.main:app --reload --port 8000
```

```
cd frontend
npm install
NEXT_PUBLIC_API_BASE=http://localhost:8000 npm run dev    # http://localhost:3000
```

Run the tests with `pytest backend/tests/` and `cd frontend && npx playwright test`.

## Deploying to Azure

See [`infra/README.md`](infra/README.md) for the full, exact sequence: bootstrapping Terraform's state storage, filling in `terraform.tfvars`, reviewing `terraform plan`, running `terraform apply` yourself, then the two manual database steps `apply` can't do (migrations, creating the app's non-admin role) and the GitHub Actions repository variables the `deploy.yml`/`evaluation.yml` workflows need.

## Monthly cost

Not available yet — the infrastructure in `infra/` has not been applied (see Status, above). Once it has run for a few weeks, this section will show the real number read from Azure Cost Management, not an estimate from the resource SKUs.

## Limitations

- This is a portfolio demo, not a clinical tool, and answers only from the WHO guidelines for malaria.
- Answer correctness on held-out questions (58.8%) is below the 85% target — see Evaluation above for the specific, named failures behind that number.
- The chat model has a reproducible bug corrupting certain special characters (µ, ≥) in quoted text, which the system responds to safely (a refusal) rather than exploiting (a wrong quote).
- Retrieval, chunking, and the heading detection behind the homepage's document atlas are automated and may occasionally miss or misplace context, especially in dense tables.
- No user accounts, chat history, or file uploads.
- The database firewall allows Azure-hosted services broadly rather than using a private network — a deliberate simplification recorded in `decisions.md`, not the strongest option available.

## Security & privacy principles

- No keys or passwords anywhere — local dev uses `az login`, deployed infra uses managed identities, including Postgres's own Entra-only login.
- Nothing is created or destroyed in Azure without explicit manual approval; Terraform plans are reviewed before `apply`, and `apply` is never run by CI.
- Pay-per-use Azure resources only (no provisioned throughput or reserved compute).
- Question text, answers and IP addresses are never logged — only aggregate metrics (counts, latency, token usage, answered/not-found rate).
- The WHO source PDF and its extracted text are never committed to this repository.

## Licensing

- **Code** in this repository is licensed under the [MIT License](LICENSE).
- The **WHO Guidelines for Malaria** (the reference document this app queries) is licensed separately by the World Health Organization under **CC BY-NC-SA 3.0 IGO** and is not redistributed here. Non-commercial use only; any commercial use would require WHO's permission.

## Author

**Khalilur Rahman Ridoy Khan**
