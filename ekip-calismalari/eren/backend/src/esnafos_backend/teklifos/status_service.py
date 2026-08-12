"""Central service-request state machine and append-only status history."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlmodel import Session, select

from ..models import ActivityLog
from ..workspace_transactions import workspace_write_lock
from .domain import ServiceRequestStatus
from .errors import TeklifosError
from .models import (
    Appointment,
    NotificationOutbox,
    Quotation,
    ServiceRequest,
    StatusHistory,
    WorkOrder,
)
from .notifications.policy import decide_notification_outcome
from .notifications.templates import generate_status_message
from .repositories import get_service_request
from .schemas import ServiceRequestRead, StatusHistoryRead, StatusTransitionResponse

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    ServiceRequestStatus.NEW.value: frozenset(
        {ServiceRequestStatus.ANALYZED.value, ServiceRequestStatus.CANCELLED.value}
    ),
    ServiceRequestStatus.ANALYZED.value: frozenset(
        {
            ServiceRequestStatus.QUOTATION_CREATED.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.QUOTATION_CREATED.value: frozenset(
        {
            ServiceRequestStatus.WAITING_CUSTOMER_APPROVAL.value,
            ServiceRequestStatus.APPROVED.value,
            ServiceRequestStatus.REJECTED.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.WAITING_CUSTOMER_APPROVAL.value: frozenset(
        {
            ServiceRequestStatus.APPROVED.value,
            ServiceRequestStatus.REJECTED.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.APPROVED.value: frozenset(
        {
            ServiceRequestStatus.APPOINTMENT_SCHEDULED.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.APPOINTMENT_SCHEDULED.value: frozenset(
        {
            ServiceRequestStatus.IN_PROGRESS.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.IN_PROGRESS.value: frozenset(
        {
            ServiceRequestStatus.WAITING_FOR_PART.value,
            ServiceRequestStatus.COMPLETED.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.WAITING_FOR_PART.value: frozenset(
        {
            ServiceRequestStatus.IN_PROGRESS.value,
            ServiceRequestStatus.CANCELLED.value,
        }
    ),
    ServiceRequestStatus.COMPLETED.value: frozenset(),
    ServiceRequestStatus.REJECTED.value: frozenset(),
    ServiceRequestStatus.CANCELLED.value: frozenset(),
}

_EMAIL_PATTERN = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
_PHONE_PATTERN = re.compile(r"(?<!\d)\+?\d(?:[\s().-]*\d){7,14}(?!\d)")


def _read_service_request(
    session: Session, business_id: UUID, request_id: UUID
) -> ServiceRequest:
    request = get_service_request(session, business_id, request_id)
    if request is None:
        raise TeklifosError(
            404, "SERVICE_REQUEST_NOT_FOUND", "Servis talebi bulunamadı."
        )
    return request


def _clean_history_note(note: str | None) -> str | None:
    if note is None:
        return None
    cleaned = note.strip()
    if not cleaned:
        return None
    if _EMAIL_PATTERN.search(cleaned) or _PHONE_PATTERN.search(cleaned):
        raise TeklifosError(
            422,
            "STATUS_NOTE_CONTAINS_PII",
            "Durum notuna telefon veya e-posta gibi kişisel bilgi eklenemez.",
        )
    return cleaned


def record_initial_status(
    session: Session,
    request: ServiceRequest,
    user_id: UUID,
) -> StatusHistory:
    history = StatusHistory(
        business_id=request.business_id,
        service_request_id=request.id,
        previous_status=None,
        new_status=request.status,
        changed_by_user_id=user_id,
        note="Servis talebi oluşturuldu.",
    )
    session.add(history)
    return history


def _latest_quotation(
    session: Session, business_id: UUID, request_id: UUID
) -> Quotation | None:
    return session.exec(
        select(Quotation)
        .where(
            Quotation.business_id == business_id,
            Quotation.service_request_id == request_id,
        )
        .order_by(Quotation.created_at.desc(), Quotation.id.desc())
    ).first()


def _work_order(
    session: Session, business_id: UUID, request_id: UUID
) -> WorkOrder | None:
    return session.exec(
        select(WorkOrder).where(
            WorkOrder.business_id == business_id,
            WorkOrder.service_request_id == request_id,
        )
    ).first()


def _scheduled_appointment(
    session: Session, business_id: UUID, request_id: UUID
) -> Appointment | None:
    return session.exec(
        select(Appointment).where(
            Appointment.business_id == business_id,
            Appointment.service_request_id == request_id,
            Appointment.status == "scheduled",
        )
    ).first()


def _validate_prerequisites(
    session: Session,
    request: ServiceRequest,
    target: str,
) -> tuple[Quotation | None, WorkOrder | None, Appointment | None]:
    quotation = _latest_quotation(session, request.business_id, request.id)
    work_order = _work_order(session, request.business_id, request.id)
    appointment = _scheduled_appointment(session, request.business_id, request.id)
    if target in {
        ServiceRequestStatus.WAITING_CUSTOMER_APPROVAL.value,
        ServiceRequestStatus.APPROVED.value,
        ServiceRequestStatus.REJECTED.value,
    } and quotation is None:
        raise TeklifosError(
            409,
            "QUOTATION_REQUIRED",
            "Bu durum değişikliği için önce teklif oluşturulmalıdır.",
        )
    if target == ServiceRequestStatus.APPOINTMENT_SCHEDULED.value and (
        appointment is None or work_order is None
    ):
        raise TeklifosError(
            409,
            "APPOINTMENT_AND_WORK_ORDER_REQUIRED",
            "Randevulu duruma geçmek için randevu ve iş emri gereklidir.",
        )
    if target in {
        ServiceRequestStatus.IN_PROGRESS.value,
        ServiceRequestStatus.WAITING_FOR_PART.value,
        ServiceRequestStatus.COMPLETED.value,
    } and work_order is None:
        raise TeklifosError(
            409,
            "WORK_ORDER_REQUIRED",
            "Bu durum değişikliği için iş emri gereklidir.",
        )
    if target == ServiceRequestStatus.COMPLETED.value and (
        work_order is None
        or work_order.actual_price is None
        or work_order.actual_duration_minutes is None
    ):
        raise TeklifosError(
            409,
            "WORK_ORDER_ACTUALS_REQUIRED",
            "İşi tamamlamadan önce gerçekleşen fiyat ve süre kaydedilmelidir.",
        )
    return quotation, work_order, appointment


def apply_status_transition(
    session: Session,
    request: ServiceRequest,
    user_id: UUID,
    target: ServiceRequestStatus | str,
    note: str | None = None,
) -> bool:
    target_value = target.value if isinstance(target, ServiceRequestStatus) else target
    if request.status == target_value:
        return False
    if target_value not in ALLOWED_TRANSITIONS.get(request.status, frozenset()):
        raise TeklifosError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"{request.status} durumundan {target_value} durumuna geçilemez.",
            {"current_status": request.status, "requested_status": target_value},
        )
    quotation, work_order, appointment = _validate_prerequisites(
        session, request, target_value
    )
    now = datetime.now(timezone.utc)
    previous = request.status
    request.status = target_value
    request.updated_at = now
    session.add(request)

    if quotation is not None:
        quotation_status = {
            ServiceRequestStatus.WAITING_CUSTOMER_APPROVAL.value: "waiting_customer",
            ServiceRequestStatus.APPROVED.value: "approved",
            ServiceRequestStatus.REJECTED.value: "rejected",
        }.get(target_value)
        if quotation_status is not None:
            quotation.status = quotation_status
            quotation.updated_by_user_id = user_id
            quotation.updated_at = now
            session.add(quotation)

    if work_order is not None and target_value in {
        ServiceRequestStatus.APPOINTMENT_SCHEDULED.value,
        ServiceRequestStatus.IN_PROGRESS.value,
        ServiceRequestStatus.WAITING_FOR_PART.value,
        ServiceRequestStatus.COMPLETED.value,
        ServiceRequestStatus.CANCELLED.value,
    }:
        work_order.status = target_value
        work_order.updated_by_user_id = user_id
        work_order.updated_at = now
        if target_value == ServiceRequestStatus.IN_PROGRESS.value:
            work_order.started_at = work_order.started_at or now
        if target_value == ServiceRequestStatus.COMPLETED.value:
            work_order.completed_at = now
        session.add(work_order)

    if appointment is not None:
        if target_value == ServiceRequestStatus.CANCELLED.value:
            appointment.status = "cancelled"
            appointment.updated_at = now
            session.add(appointment)
        elif target_value == ServiceRequestStatus.COMPLETED.value:
            appointment.status = "completed"
            appointment.updated_at = now
            session.add(appointment)

    session.add(
        StatusHistory(
            business_id=request.business_id,
            service_request_id=request.id,
            previous_status=previous,
            new_status=target_value,
            changed_by_user_id=user_id,
            note=_clean_history_note(note),
            created_at=now,
        )
    )
    session.add(
        ActivityLog(
            business_id=request.business_id,
            actor_user_id=user_id,
            action="teklifos.service_request.status_changed",
            entity_type="service_request",
            entity_id=request.id,
            details={"previous_status": previous, "new_status": target_value},
        )
    )
    return True

def transition_service_request(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    request_id: UUID,
    target: ServiceRequestStatus,
    note: str | None,
    idempotency_key: str | None = None,
    public_url_base: str = "teklifos://",
) -> tuple[StatusTransitionResponse, uuid.UUID | None]:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        # Need to import locally to avoid circular dependencies if any, but it's safe here
        from .permissions import require_fresh_write_role
        require_fresh_write_role(session, business_id, user_id)
        
        request = _read_service_request(session, business_id, request_id)
        
        # We need the customer to know consent
        from .models import Customer
        customer = session.exec(select(Customer).where(Customer.id == request.customer_id)).first()
        if not customer:
            raise TeklifosError(404, "CUSTOMER_NOT_FOUND", "Müşteri bulunamadı.")
            
        changed = apply_status_transition(session, request, user_id, target, note)
        
        # Notification decision
        outcome, channel = decide_notification_outcome(customer)
        outbox_id = None
        
        # Only if status changed and we want to queue
        if changed and outcome == "QUEUED" and channel:
            # We generate idempotency key based on status and request id
            key = idempotency_key or f"status_change_{request.id}_{target.value}"
            
            # Message generation
            msg = generate_status_message(request, target.value, public_url_base)
            
            new_outbox_id = uuid.uuid4()
            
            # Fetch the status history ID we just created
            history_id = session.exec(
                select(StatusHistory.id)
                .where(StatusHistory.service_request_id == request.id)
                .order_by(StatusHistory.created_at.desc())
            ).first()
            
            stmt = (
                sqlite_insert(NotificationOutbox)
                .values(
                    id=new_outbox_id,
                    business_id=business_id,
                    service_request_id=request.id,
                    customer_id=customer.id,
                    status_history_id=history_id or uuid.uuid4(),
                    channel=channel,
                    event_type=f"status_change_{target.value}",
                    recipient=customer.phone,
                    message=msg,
                    provider="mock_sms_whatsapp_provider",
                    status="QUEUED",
                    idempotency_key=key,
                    attempt_count=0
                )
                .on_conflict_do_nothing(index_elements=["idempotency_key"])
                .returning(NotificationOutbox.id)
            )
            
            returned_id = session.execute(stmt).scalar_one_or_none()
            if returned_id:
                outbox_id = returned_id
        
        if not changed and outcome == "QUEUED":
            # If nothing changed, we don't send notification again
            outcome = "NOT_REQUIRED"
            
        session.commit()
        session.refresh(request)
        
        response = StatusTransitionResponse(
            service_request=ServiceRequestRead.model_validate(request),
            notification_outcome=outcome
        )
        return response, outbox_id


def list_status_history(
    session: Session, business_id: UUID, request_id: UUID
) -> list[StatusHistoryRead]:
    _read_service_request(session, business_id, request_id)
    records = session.exec(
        select(StatusHistory)
        .where(
            StatusHistory.business_id == business_id,
            StatusHistory.service_request_id == request_id,
        )
        .order_by(StatusHistory.created_at, StatusHistory.id)
    ).all()
    return [StatusHistoryRead.model_validate(record) for record in records]
