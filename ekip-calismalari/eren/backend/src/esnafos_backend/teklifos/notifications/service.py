import logging
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from esnafos_backend.database import engine
from esnafos_backend.teklifos.models import NotificationOutbox
from sqlalchemy import select, update
from sqlmodel import Session

logger = logging.getLogger(__name__)

def _utc_now() -> datetime:
    return datetime.now(timezone.utc)

def mock_provider_send(channel: str, recipient: str, message: str, provider: str) -> str:
    """Mock sending the message via provider. Sleeps to simulate latency."""
    logger.info(f"Mock Provider '{provider}': Sending {channel} to {recipient}: {message}")
    # Simulated provider HTTP delay
    time.sleep(0.5) 
    return f"mock_msg_id_{uuid.uuid4().hex[:8]}"

def claim_and_process_notification(outbox_id: uuid.UUID) -> None:
    """
    Atomically claims a QUEUED or failed notification, extracts primitive data,
    closes the session, calls the provider, and updates the result in a new session.
    """
    with Session(engine) as session:
        # Atomic claim
        now = _utc_now()
        stmt = (
            update(NotificationOutbox)
            .where(NotificationOutbox.id == outbox_id)
            .where(NotificationOutbox.status.in_(["QUEUED", "FAILED"]))
            .where(NotificationOutbox.attempt_count < 3)
            .values(
                status="PROCESSING",
                last_attempt_at=now,
                attempt_count=NotificationOutbox.attempt_count + 1,
                updated_at=now
            )
        )
        result = session.execute(stmt)
        if result.rowcount == 0:
            logger.warning(f"Failed to claim outbox_id {outbox_id}. It may be PROCESSING or exhausted.")
            session.commit()
            return
            
        session.commit()
        
        # Extract primitive data
        outbox_row = session.execute(
            select(
                NotificationOutbox.channel, 
                NotificationOutbox.recipient, 
                NotificationOutbox.message, 
                NotificationOutbox.provider
            ).where(NotificationOutbox.id == outbox_id)
        ).first()
        
        if not outbox_row:
            return
            
        channel, recipient, message, provider = outbox_row
    
    # Session is now closed. Safe to call provider (no locks held).
    try:
        # Strict timeout on provider call
        # In a real async/sync library this would be requests.post(..., timeout=5)
        # Here we just mock it, but wrap it to simulate timeout behavior if needed.
        # Since this is a mock, we just call it directly.
        provider_message_id = mock_provider_send(channel, recipient, message, provider)
        new_status = "SENT"
        error_msg = None
    except Exception as e:  # noqa: BLE001
        logger.error(f"Provider failed for {outbox_id}: {e}")
        new_status = "FAILED"
        error_msg = str(e)
        provider_message_id = None
        
    # Open new session to record outcome
    with Session(engine) as session:
        now = _utc_now()
        values = {
            "status": new_status,
            "updated_at": now,
        }
        if provider_message_id:
            values["provider_message_id"] = provider_message_id
            values["sent_at"] = now
        if error_msg:
            values["error_message"] = error_msg
            
        session.execute(
            update(NotificationOutbox)
            .where(NotificationOutbox.id == outbox_id)
            .values(**values)
        )
        session.commit()

def run_recovery_sync(stop_event: threading.Event) -> None:
    """
    Background worker that runs endlessly (polling) or periodically to retry FAILED 
    or stuck PROCESSING outbox records.
    """
    logger.info("Starting Notification Recovery Thread...")
    while not stop_event.is_set():
        try:
            with Session(engine) as session:
                now = _utc_now()
                # 1. Timeout stuck PROCESSING records (older than 10 minutes)
                stale_threshold = now - timedelta(minutes=10)
                session.execute(
                    update(NotificationOutbox)
                    .where(NotificationOutbox.status == "PROCESSING")
                    .where(NotificationOutbox.last_attempt_at < stale_threshold)
                    .values(
                        status="FAILED",
                        error_message="Provider timeout (stale processing)",
                        updated_at=now
                    )
                )
                session.commit()
                
                # 2. Pick up to 50 QUEUED or FAILED records
                records = session.execute(
                    select(NotificationOutbox.id)
                    .where(NotificationOutbox.status.in_(["QUEUED", "FAILED"]))
                    .where(NotificationOutbox.attempt_count < 3)
                    .order_by(NotificationOutbox.created_at.asc())
                    .limit(50)
                ).scalars().all()
                
            for outbox_id in records:
                if stop_event.is_set():
                    break
                # Each is isolated. One failure won't stop the loop.
                try:
                    claim_and_process_notification(outbox_id)
                except Exception as e:  # noqa: BLE001
                    logger.error(f"Error in recovery loop for {outbox_id}: {e}")
                    
        except Exception as e:  # noqa: BLE001
            logger.error(f"Critical error in recovery outer loop: {e}")
            
        # Sleep periodically (e.g. 10 seconds), checking stop_event efficiently
        stop_event.wait(10.0)
