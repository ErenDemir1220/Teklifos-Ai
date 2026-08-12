"""Alembic environment for EsnafOS AI."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import (
    MetaData,
    Table,
    engine_from_config,
    func,
    inspect,
    pool,
    select,
)
from sqlmodel import SQLModel

from esnafos_backend import models  # noqa: F401
from esnafos_backend.config import DATABASE_URL
from esnafos_backend.teklifos import models as teklifos_models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def _clean_empty_sqlite_batch_tables(connection) -> None:
    if connection.dialect.name != "sqlite":
        return
    for table_name in inspect(connection).get_table_names():
        if not table_name.startswith("_alembic_tmp_"):
            continue
        table = Table(table_name, MetaData(), autoload_with=connection)
        row_count = connection.execute(
            select(func.count()).select_from(table)
        ).scalar_one()
        if row_count:
            raise RuntimeError(
                f"Alembic geçici tablosu veri içeriyor: {table_name}. "
                "Otomatik temizleme yapılmadı."
            )
        table.drop(connection)


def _configure(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        _clean_empty_sqlite_batch_tables(connection)
        context.run_migrations()


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        _configure(supplied_connection)
        return

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _configure(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
