import json
import logging
from uuid import UUID

from sqlmodel import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from esnafos_backend.teklifos.models import Customer, NotificationOutbox, ServiceRequest
from esnafos_backend.teklifos.notifications.policy import decide_notification_outcome

logger = logging.getLogger(__name__)

def add_notification_outbox(
    session: Session,
    idempotency_key: str,
    event_type: str,
    recipient_customer_id: UUID,
    data: dict,
) -> None:
    """
    Inserts a notification outbox record using SQLite's ON CONFLICT DO NOTHING.
    If the insert is ignored (conflict), it does nothing (no duplicate).
    """
    customer = session.get(Customer, recipient_customer_id)
    if not customer:
        logger.warning(f"Customer {recipient_customer_id} not found for notification.")
        return

    outcome, channel = decide_notification_outcome(customer)
    request_id = data.get("request_id")
    business_id = data.get("business_id")
    
    # Generate message based on event type
    message = f"TeklifOS: Yeni işlem ({event_type})."
    if event_type == "REQUEST_CREATED_DIRECT":
        message = "Servis talebiniz başarıyla oluşturuldu ve işletmeye iletildi."
    elif event_type == "REQUEST_CREATED_IN_POOL":
        message = "Servis talebiniz havuza eklendi. Uygun bir işletme yakında sizinle iletişime geçecektir."
    elif event_type == "REQUEST_CLAIMED":
        message = "Havuzdaki servis talebiniz bir işletme tarafından devralındı."
    elif event_type == "REQUEST_CANCELLED":
        message = "Servis talebiniz başarıyla iptal edildi."

    # SQLite specific upsert
    stmt = (
        sqlite_insert(NotificationOutbox)
        .values(
            business_id=UUID(business_id) if business_id else None,
            service_request_id=UUID(request_id) if request_id else UUID(int=0),
            customer_id=recipient_customer_id,
            channel=channel or "NONE",
            event_type=event_type,
            recipient=customer.phone or customer.email or "unknown",
            message=message,
            provider="dummy_provider",
            status="QUEUED" if outcome == "QUEUED" else "SKIPPED",
            idempotency_key=idempotency_key,
        )
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
        .returning(NotificationOutbox.id)
    )

    outbox_id = session.execute(stmt).scalar_one_or_none()
    if outbox_id:
        logger.info(f"Queued notification outbox {outbox_id} for event {event_type}")
    else:
        logger.info(f"Duplicate notification {idempotency_key} ignored.")
