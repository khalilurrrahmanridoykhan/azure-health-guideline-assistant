import psycopg
from azure.identity import DefaultAzureCredential
from pgvector.psycopg import register_vector
from psycopg.conninfo import make_conninfo

from backend.app.config import Settings

# Scope for an Entra ID token used as the password for Azure Database for
# PostgreSQL Flexible Server's AAD auth - see build brief section 11
# (Entra-only login, no stored password).
POSTGRES_AAD_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


def connection_string(settings: Settings) -> str:
    """Local dev: the docker-compose Postgres's throwaway password.

    Azure: no password is configured, so a fresh Entra ID token stands in
    for one instead, via the app's managed identity (DefaultAzureCredential).
    The database user is the non-admin AAD role created for that identity
    (see backend/scripts/grant_app_role.py) - never the AAD admin.
    """
    if settings.database_password:
        password = settings.database_password
        sslmode = "prefer"
    else:
        password = DefaultAzureCredential().get_token(POSTGRES_AAD_SCOPE).token
        sslmode = "require"
    # make_conninfo (not an f-string): the connecting user can be an Entra
    # UPN containing "#" or "@" (e.g. the AAD admin, when Alembic runs as
    # the owner rather than the app's own identity) - those would corrupt
    # a hand-built "key=value" string.
    return make_conninfo(
        host=settings.database_host,
        port=settings.database_port,
        dbname=settings.database_name,
        user=settings.database_user,
        password=password,
        sslmode=sslmode,
    )


def connect(settings: Settings) -> psycopg.Connection:
    return psycopg.connect(connection_string(settings))


def connect_with_vector(settings: Settings) -> psycopg.Connection:
    """Same connection, with the pgvector type adapter registered so a
    Python list can be passed directly as a vector query parameter.
    """
    conn = connect(settings)
    register_vector(conn)
    return conn
