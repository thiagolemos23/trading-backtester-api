from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

# Este 'config' aponta para o alembic.ini
config = context.config

# Logging do Alembic (usa alembic.ini)
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Importa o Base do seu projeto (app/database.py)
# e expõe a metadata p/ autogenerate
from app.database import Base  # noqa: E402
target_metadata = Base.metadata


def get_url() -> str:
    """
    Usa DATABASE_URL do ambiente (docker-compose) se existir,
    senão cai no sqlalchemy.url do alembic.ini.
    """
    env_url = os.environ.get("DATABASE_URL")
    if env_url:
        return env_url
    return config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        compare_server_default=True,
        include_schemas=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        {"sqlalchemy.url": get_url()},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            include_schemas=False,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
