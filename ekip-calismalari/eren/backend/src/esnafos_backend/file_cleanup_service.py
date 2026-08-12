"""Durable, retryable delivery for local storage deletion outbox tasks."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Session, select

from .image_storage import delete_stored_image
from .models import FileCleanupTask

logger = logging.getLogger(__name__)


def process_file_cleanup_tasks(
    session: Session,
    task_ids: list[UUID] | None = None,
    *,
    limit: int = 100,
) -> None:
    """Try pending deletions and leave failed entries available for retry."""

    statement = select(FileCleanupTask).where(FileCleanupTask.status == "pending")
    if task_ids is not None:
        statement = statement.where(FileCleanupTask.id.in_(task_ids))
    tasks = session.exec(
        statement.order_by(FileCleanupTask.created_at).limit(limit)
    ).all()
    for task in tasks:
        task.attempts += 1
        task.updated_at = datetime.now(timezone.utc)
        try:
            delete_stored_image(task.storage_locator)
        except OSError as exc:
            task.last_error = type(exc).__name__
            logger.warning(
                "Product image cleanup remains pending",
                extra={"cleanup_task_id": str(task.id)},
            )
        else:
            task.status = "completed"
            task.last_error = None
        session.add(task)
    try:
        session.commit()
    except Exception:  # pragma: no cover - defensive after primary commit
        session.rollback()
        logger.exception("Could not persist product image cleanup task state")
