from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from backend.app.config import get_settings
from backend.app.db import connect

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# No ORM models: migrations are raw SQL (op.execute), so there is no
# metadata to autogenerate against.
target_metadata = None

# Offline mode (`alembic upgrade head --sql`, emitting literal SQL without
# connecting) isn't used anywhere in this project - only the dialect name
# matters here, not real credentials.
_OFFLINE_URL = "postgresql+psycopg://"


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode: emit SQL, never connect."""
    context.configure(
        url=_OFFLINE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations with the exact same connection logic the app itself
    uses (backend/app/db.py), instead of a URL Alembic builds on its own.
    That's deliberate: this app's connection isn't just a URL. Locally
    it's a password; against Azure it's a short-lived Entra ID token
    fetched at connect time, and the username can contain characters
    (`#`, `@`) that would corrupt a hand-built URL string. `creator`
    hands SQLAlchemy a DBAPI connection it didn't build itself - a
    documented way to use SQLAlchemy's own connection/transaction
    handling (which Alembic needs) without going through a URL at all.
    """
    settings = get_settings()
    engine = create_engine(
        "postgresql+psycopg://", creator=lambda: connect(settings), poolclass=pool.NullPool
    )
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
