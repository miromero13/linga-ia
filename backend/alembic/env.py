"""Alembic environment for local and production database migrations."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.db.base import Base
from app.shared import models as shared_models  # noqa: F401
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.staff import models as staff_models  # noqa: F401
from app.modules.patients import models as patient_models  # noqa: F401
from app.modules.appointments import models as appointment_models  # noqa: F401
from app.modules.consultations import models as consultation_models  # noqa: F401
from app.modules.translator import models as translator_models  # noqa: F401
from app.modules.datasets import models as dataset_models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
