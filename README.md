# Azure Health Guideline Assistant

A retrieval-augmented question-answering web app over the **WHO Guidelines for Malaria**. Every answer cites the exact page and section it came from. If the guideline doesn't contain the answer, the app says so instead of guessing.

> **Portfolio / demo project.** Not a clinical tool. Not produced or endorsed by WHO. Do not enter patient information.

## Status

🚧 Early stage — architecture and build plan are defined in [`HEALTH_ASSISTANT_BUILD.md`](HEALTH_ASSISTANT_BUILD.md); implementation has not started yet. This README will be filled in with real evaluation scores, cost figures and a live demo link as each phase ships.

## What this project demonstrates

- **Retrieval-Augmented Generation (RAG)** with citation verification — every claim the model makes is checked against the source chunk in code before it's returned.
- **Azure cloud architecture**: Azure AI Foundry (chat + embeddings), Azure Container Apps (scale-to-zero), PostgreSQL Flexible Server with `pgvector`, Application Insights.
- **Infrastructure as Code** with Terraform (`azurerm` provider).
- **CI/CD** via GitHub Actions using OIDC federated credentials — no stored cloud secrets.
- **Keyless auth throughout**: `DefaultAzureCredential` and managed identities everywhere; no API keys in code, config, or logs.
- **AI evaluation**: a tracked question set (answerable / out-of-scope / adversarial) scored on retrieval hit rate, citation accuracy, answer correctness and refusal accuracy.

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

Full build plan, data model, API design and phased delivery checklist: [`HEALTH_ASSISTANT_BUILD.md`](HEALTH_ASSISTANT_BUILD.md).

## Security & privacy principles

- No keys or passwords anywhere — local dev uses `az login`, deployed infra uses managed identities.
- Nothing is created or destroyed in Azure without explicit manual approval; Terraform plans are reviewed before `apply`.
- Pay-per-use Azure resources only (no provisioned throughput or reserved compute).
- Question text, answers and IP addresses are never logged — only aggregate metrics (counts, latency, token usage, answered/not-found rate).
- The WHO source PDF and its extracted text are never committed to this repository.

## Licensing

- **Code** in this repository is licensed under the [MIT License](LICENSE).
- The **WHO Guidelines for Malaria** (the reference document this app queries) is licensed separately by the World Health Organization under **CC BY-NC-SA 3.0 IGO** and is not redistributed here. Non-commercial use only; any commercial use would require WHO's permission.

## Author

**Khalilur Rahman Ridoy Khan**
