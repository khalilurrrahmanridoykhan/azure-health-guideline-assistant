"""One-time setup, run once by the owner after `terraform apply` (Phase 6).

Azure Database for PostgreSQL Flexible Server's Entra-only login has no
Terraform resource for "create this AAD principal as a database role" -
that has to happen inside the database itself, authenticated as the AAD
admin (Terraform only creates the *admin*; see
infra/postgres.tf -> azurerm_postgresql_flexible_server_active_directory_administrator).

This script connects as the signed-in owner (who is that AAD admin, via
`az login`) and creates a non-admin role for the app's managed identity,
using `pgaadauth_create_principal` - a function built into Flexible
Server for exactly this, not a regular extension. Per Microsoft's own
docs, that function must be called while connected to the server's
built-in `postgres` database, not the application database - so this
script connects there first, then reconnects to --dbname to run the
GRANTs. It then grants that role only what the app actually uses:
read-only on `documents`/`chunks`, and read/write (never delete) on
`daily_usage` - nothing administrative, and nothing on tables the app
never touches.

Run once per environment, after Terraform has created the server and the
app's user-assigned identity, and after Alembic migrations have created
the tables:

    python -m backend.scripts.grant_app_role \\
        --host health-assistant-pg.postgres.database.azure.com \\
        --dbname health_assistant \\
        --app-identity-name health-assistant-app \\
        --admin-user you@example.com

Re-running is safe: this script checks `pg_roles` before calling
`pgaadauth_create_principal` (which errors on an existing role, unlike a
plain `GRANT`), and the GRANTs themselves are idempotent.
"""

import argparse

import psycopg
from azure.identity import DefaultAzureCredential
from psycopg import sql
from psycopg.conninfo import make_conninfo

from backend.app.db import POSTGRES_AAD_SCOPE


def _admin_conninfo(host: str, port: int, dbname: str, admin_user: str) -> str:
    token = DefaultAzureCredential().get_token(POSTGRES_AAD_SCOPE).token
    return make_conninfo(
        host=host, port=port, dbname=dbname, user=admin_user, password=token, sslmode="require"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--host", required=True, help="the Flexible Server's FQDN")
    parser.add_argument("--dbname", default="health_assistant")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument(
        "--app-identity-name",
        required=True,
        help="the app's user-assigned managed identity's name (infra/identity.tf) - "
        "becomes the Postgres role name",
    )
    parser.add_argument(
        "--admin-user",
        required=True,
        help="the Entra UPN of the signed-in AAD administrator (matches "
        "owner_principal_name in infra/terraform.tfvars) - libpq has no "
        "way to infer this on its own, it does not default to the OS user",
    )
    args = parser.parse_args()
    role = sql.Identifier(args.app_identity_name)

    # pgaadauth_create_principal is only callable while connected to the
    # built-in "postgres" database, not the application database.
    admin_root_conninfo = _admin_conninfo(args.host, args.port, "postgres", args.admin_user)
    print(f"Connecting to {args.host}/postgres as {args.admin_user}...")
    with psycopg.connect(admin_root_conninfo, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (args.app_identity_name,))
        if cur.fetchone():
            print(f"Role {args.app_identity_name!r} already exists - not re-creating it.")
        else:
            cur.execute(
                "SELECT * FROM pgaadauth_create_principal(%s, false, false)",
                (args.app_identity_name,),
            )
            print(f"Created role {args.app_identity_name!r}.")

    # The GRANTs themselves target the application database.
    admin_conninfo = _admin_conninfo(args.host, args.port, args.dbname, args.admin_user)
    print(f"Connecting to {args.host}/{args.dbname} as {args.admin_user}...")
    with psycopg.connect(admin_conninfo, autocommit=True) as conn, conn.cursor() as cur:
        dbname = sql.Identifier(args.dbname)
        cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(dbname, role))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        cur.execute(sql.SQL("GRANT SELECT ON documents, chunks TO {}").format(role))
        cur.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON daily_usage TO {}").format(role))

    print(f"Granted non-admin access on {args.dbname} to role {args.app_identity_name!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
