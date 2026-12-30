"""One-time setup, run once by the owner after `terraform apply` (Phase 6).

Azure Database for PostgreSQL Flexible Server's Entra-only login has no
Terraform resource for "create this AAD principal as a database role" -
that has to happen inside the database itself, authenticated as the AAD
admin (Terraform only creates the *admin*; see
infra/postgres.tf -> azurerm_postgresql_flexible_server_active_directory_administrator).

This script connects as the signed-in owner (who is that AAD admin, via
`az login`) and creates a non-admin role for the app's managed identity,
using `pgaadauth_create_principal` - a function built into Flexible
Server for exactly this, not a regular extension. It then grants that
role only what the app needs: read/write on the existing tables, nothing
administrative.

Run once per environment, after Terraform has created the server and the
app's user-assigned identity, and after Alembic migrations have created
the tables:

    python -m backend.scripts.grant_app_role \\
        --host health-assistant-pg.postgres.database.azure.com \\
        --dbname health_assistant \\
        --app-identity-name health-assistant-app

Re-running is safe: `pgaadauth_create_principal` and the GRANTs are
idempotent.
"""

import argparse

import psycopg
from azure.identity import DefaultAzureCredential
from psycopg import sql

from backend.app.db import POSTGRES_AAD_SCOPE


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
    args = parser.parse_args()

    token = DefaultAzureCredential().get_token(POSTGRES_AAD_SCOPE).token
    admin_conn_string = (
        f"host={args.host} port={args.port} dbname={args.dbname} "
        f"password={token} sslmode=require"
    )
    # libpq takes the connecting AAD principal's name from the OS user by
    # default; az login's signed-in user already matches the AAD admin
    # Terraform configured, so no explicit user= is needed here.

    print(f"Connecting to {args.host}/{args.dbname} as the AAD admin...")
    with psycopg.connect(admin_conn_string, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM pgaadauth_create_principal(%s, false, false)",
            (args.app_identity_name,),
        )
        role = sql.Identifier(args.app_identity_name)
        dbname = sql.Identifier(args.dbname)
        cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(dbname, role))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        cur.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(role)
        )
        cur.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(role))
        cur.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(role)
        )
        cur.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {}"
            ).format(role)
        )

    print(f"Granted non-admin access on {args.dbname} to role {args.app_identity_name!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
