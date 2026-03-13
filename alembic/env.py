"""
Alembic migration environment.
Configured for ClinicFlow's SQLAlchemy 2.0 models.

Key configuration:
  - target_metadata: points to our Base.metadata so Alembic knows all tables
  - run_migrations_online: uses the sync engine (asyncpg doesn't work with Alembic)
  - compare_type=True: Alembic detects column type changes (not just additions/removals)
"""
import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Add the project root to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import ALL models via __init__.py — this is critical for Alembic to detect all tables
from app.models import Base  # noqa: E402  (import after sys.path insert)
from app.core.config import settings  # noqa: E402

# Alembic Config object (reads alembic.ini)
config = context.config

# Set up logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# This is what Alembic inspects to find your tables
target_metadata = Base.metadata

# Override the sqlalchemy.url from alembic.ini with our settings
# This means we never hardcode the DB URL in alembic.ini
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL_SYNC)


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    Generates SQL scripts without connecting to the database.
    Useful for reviewing what would be executed.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,      # Detect column type changes
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    Connects to the database and applies migrations directly.
    This is the normal mode: alembic upgrade head
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # Don't pool for migrations
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
