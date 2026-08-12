"""Serialize writes that enforce per-workspace invariants and plan limits."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock, RLock
from uuid import UUID

from sqlmodel import Session, select

from .models import Business

_lock_registry_guard = Lock()
_sqlite_workspace_locks: dict[UUID, RLock] = {}


def _sqlite_lock_for(business_id: UUID) -> RLock:
    with _lock_registry_guard:
        return _sqlite_workspace_locks.setdefault(business_id, RLock())


@contextmanager
def workspace_write_lock(
    session: Session, business_id: UUID
) -> Iterator[Business | None]:
    """Lock a workspace until the caller commits or rolls back.

    PostgreSQL uses a real row lock. SQLite has no ``SELECT FOR UPDATE``;
    development and tests therefore use a process-local lock and restart the
    read transaction after acquiring it so limit checks see the latest commit.
    Production deployments are expected to use PostgreSQL.
    """

    bind = session.get_bind()
    if bind.dialect.name == "sqlite":
        lock = _sqlite_lock_for(business_id)
        with lock:
            session.rollback()
            business = session.exec(
                select(Business).where(Business.id == business_id)
            ).first()
            yield business
        return

    business = session.exec(
        select(Business)
        .where(Business.id == business_id)
        .with_for_update()
    ).first()
    yield business
