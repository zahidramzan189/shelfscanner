from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import app  # noqa: F401  (adds repo root to sys.path for the `ai` package)
import app.models  # noqa: F401  (registers all tables)
from app.core.config import get_settings
from app.core.database import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
target_metadata = Base.metadata
# Indexes created with raw SQL in migrations (expression / pgvector HNSW) are not modelled in SQLAlchemy.
RAW_SQL_INDEXES = {"ix_books_fts", "ix_books_text_embedding_hnsw", "ix_book_images_embedding_hnsw"}


def include_object(obj, name, type_, reflected, compare_to):
    return not (type_ == "index" and name in RAW_SQL_INDEXES)


def run_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.",
                                     poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True, include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
