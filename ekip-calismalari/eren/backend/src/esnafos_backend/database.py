"""Database engine and request-scoped sessions."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from threading import Lock

from alembic import command
from alembic.config import Config
from sqlalchemy import event, inspect, text
from sqlmodel import Session, create_engine

from .config import DATABASE_URL

connect_args = (
    {"check_same_thread": False, "timeout": 30}
    if DATABASE_URL.startswith("sqlite")
    else {}
)
engine = create_engine(DATABASE_URL, connect_args=connect_args)


if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _enable_sqlite_integrity(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()


BACKEND_ROOT = Path(__file__).resolve().parents[2]
_migration_lock = Lock()


def migrate_database() -> None:
    """Upgrade an empty or Alembic-managed database to the latest revision."""

    with _migration_lock, engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            # One fixed application-level key serializes startup migrations
            # across multiple API instances using the same database.
            connection.execute(text("SELECT pg_advisory_xact_lock(17072026)"))

        existing_tables = set(inspect(connection).get_table_names())
        if existing_tables and "alembic_version" not in existing_tables:
            raise RuntimeError(
                "Veritabanında Alembic tarafından yönetilmeyen mevcut tablolar var. "
                "Veriyi yedekleyip uygun bir başlangıç revizyonuna taşıyın; uygulama "
                "veri kaybı riskiyle otomatik damgalama yapmayacak."
            )

        alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
        alembic_config.set_main_option(
            "script_location", str(BACKEND_ROOT / "migrations")
        )
        alembic_config.set_main_option(
            "sqlalchemy.url", DATABASE_URL.replace("%", "%%")
        )
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")


def create_db_and_tables() -> None:
    """Backward-compatible alias; schema changes are managed by Alembic."""

    migrate_database()


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
