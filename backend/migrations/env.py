from alembic import context
from sqlalchemy import engine_from_config, pool

from agora_api import features, models  # noqa: F401
from agora_api.models import Base
from agora_api.settings import settings

config = context.config

# Alembic utilise une connexion dédiée si elle est configurée.
# Le fallback conserve la compatibilité avec la configuration actuelle.
migration_database_url = (
    settings.migration_database_url or settings.database_url
)

# Doubler les caractères % pour éviter leur interprétation
# comme variables d'interpolation par ConfigParser.
config.set_main_option(
    "sqlalchemy.url",
    migration_database_url.replace("%", "%%"),
)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=migration_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        {"sqlalchemy.url": migration_database_url},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        if settings.migration_role:
            role_identifier = connection.dialect.identifier_preparer.quote(
                settings.migration_role
            )
            connection.exec_driver_sql(f"SET ROLE {role_identifier}")
            connection.commit()

        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
