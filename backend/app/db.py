import psycopg

from backend.app.config import Settings


def connection_string(settings: Settings) -> str:
    """Local dev only: user/password auth against the docker-compose Postgres.

    Azure uses Entra-only login with a managed identity; that connection path
    is added when the app is deployed (later phase), not for local ingestion.
    """
    if not settings.database_password:
        raise RuntimeError(
            "DATABASE_PASSWORD is not set. This helper is for local development "
            "against the docker-compose Postgres only."
        )
    return (
        f"host={settings.database_host} port={settings.database_port} "
        f"dbname={settings.database_name} user={settings.database_user} "
        f"password={settings.database_password}"
    )


def connect(settings: Settings) -> psycopg.Connection:
    return psycopg.connect(connection_string(settings))
