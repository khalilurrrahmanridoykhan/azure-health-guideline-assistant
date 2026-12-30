# Infrastructure decisions (Phase 6)

Trade-offs made while building `infra/` and the GitHub Actions workflows,
recorded as the build brief asks (section 11).

## Database network access: Azure-services firewall rule, not a private network

`azurerm_postgresql_flexible_server.main` has `public_network_access_enabled
= true` and one firewall rule, `AllowAllAzureServices` (the documented
`0.0.0.0`/`0.0.0.0` sentinel), rather than a VNet-integrated private
endpoint.

**Why:** this is "the simple version" the build brief names explicitly
(section 11) - it keeps the config small and free of extra networking
resources (VNet, subnet delegation, private DNS zone) for a demo
project. The connection is still TLS-required and Entra-only login, so
the exposure is "any Azure-hosted workload can attempt a connection,"
not "anyone on the internet" - an attacker still needs a valid Entra
token for a role actually granted inside the database.

**The stronger option:** a private endpoint + VNet integration for both
the Container App and the Flexible Server, with public access turned
off entirely. That is the right call for anything beyond a portfolio
demo; it was not done here to keep the resource list matching section
11 exactly.

## The container image is a public GHCR package, not a private one with stored credentials

`ghcr.io` has no Azure AD integration, so Container Apps can only pull
from it anonymously (public) or with a static username/token in the
`registry` block. A stored GHCR token would be exactly the kind of
secret build brief rule 1 rules out, so the image is kept **public**
instead (`.github/workflows/deploy.yml` tries to set this after every
push; it's also a one-time manual setting in the package's GitHub
page if that step lacks the rights to do it).

**Why this is an acceptable trade-off:** the repository is already
public and the image contains nothing sensitive - no secrets, no WHO
PDF (never committed, build brief rule 6), nothing that isn't already
visible in the source. Making the image private would need Azure
Container Registry (with a managed-identity `AcrPull` role instead of
GHCR) rather than GHCR, which the build brief names as the registry
(section 11's tech list) - that's a reasonable future change if the
image ever needs to stop being public.

## Evaluation workflow: a firewall exception only when it's actually used

The app's Postgres firewall only allows Azure services through -
GitHub-hosted runners are not Azure services and have no fixed IP
range Terraform could allow permanently without effectively opening the
database to a large chunk of the public internet.

**Decision:** `.github/workflows/evaluation.yml` is left needing one
manual, temporary firewall rule (GitHub's documented runner IP ranges),
opened only around a deliberate run and removed afterward - documented
in `infra/README.md`. This keeps the default, permanent state tight
(Azure services only) at the cost of one extra manual step on the rare
occasions this manual, paid-token workflow is actually used.

## Consumption Container Apps environment, no workload profiles

`azurerm_container_app_environment.main` has no `workload_profile`
block, which gives the classic Consumption-only environment (scale to
zero, pay per use) rather than the newer workload-profile model.

**Why:** matches build brief section 11 exactly ("Consumption, 0.5
vCPU, 1 GiB, min 0, max 1 replica") with the smallest config; workload
profiles exist for mixing Consumption with dedicated compute, which
this project doesn't need.

## PostgreSQL version and storage tier left to Azure's default

`version = "16"` is pinned explicitly (a supported major that includes
`pgvector`); `storage_tier` is left computed rather than set, since
Azure derives a sensible default from `storage_mb = 32768` and setting
it explicitly added no real control for this project's needs.
