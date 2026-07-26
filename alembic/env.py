"""
Alembic environment script.

Two things make this different from the stock template Alembic generates:

1. `target_metadata` points at `app.database.base.Base.metadata` — the
   MetaData actually populated by every domain model (Phases 5-8), not
   the separate, unused `Base` defined in `app.database.postgres`. All
   of `reference.py`, `person.py`, `fir.py`, `case.py`, and
   `associations.py` import Base from `app.database.base`, so that is
   the only MetaData that reflects the real schema. `app.models` is
   imported below for the same reason `app/models/__init__.py` exists:
   a class only registers with `Base.metadata` once its module has
   actually executed.

2. The connection URL is never read from `alembic.ini`. It's built at
   runtime from `Settings.postgres_dsn_sync` (`app.core.config`), which
   is itself sourced from environment variables — so no database
   credentials need to live in a version-controlled `.ini` file.
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.database.base import Base
import app.models  # noqa: F401 - populates Base.metadata; see docstring above

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override whatever placeholder is in alembic.ini with the real DSN,
# sourced from the same Settings object the FastAPI app uses.
config.set_main_option("sqlalchemy.url", get_settings().postgres_dsn_sync)

# The single source of truth for autogenerate: populated by importing
# app.models above.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # Without these, autogenerate only detects added/removed
            # tables and columns — it would silently ignore a column
            # type change (e.g. str -> UUID) or a change to a
            # server_default (e.g. gen_random_uuid() swapped later),
            # both of which are real schema changes this project cares
            # about per the Phase 3 blueprint.
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()