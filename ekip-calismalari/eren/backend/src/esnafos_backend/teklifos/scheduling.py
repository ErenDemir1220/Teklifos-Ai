"""Conflict-safe appointment suggestions and creation for TEKLIFOS."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models import ActivityLog, Business, UserAccount
from ..workspace_transactions import workspace_write_lock
from .errors import TeklifosError
from .models import Appointment, Estimation, Quotation, ServiceRequest
from .permissions import require_fresh_write_role
from .schemas import AppointmentCreate, AppointmentRead, AppointmentSuggestionRead
from .services import read_service_request
from .status_service import apply_status_transition
from .work_orders import ensure_work_order
from .workflow_members import active_technicians, require_active_technician

ISTANBUL = ZoneInfo("Europe/Istanbul")
UTC = timezone.utc
SUGGESTION_DAYS = 30


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _overlaps(
    starts_at: datetime,
    ends_at: datetime,
    existing_start: datetime,
    existing_end: datetime,
) -> bool:
    return starts_at < existing_end and ends_at > existing_start


def _duration_minutes(
    session: Session, business: Business, request: ServiceRequest
) -> int:
    quotation = session.exec(
        select(Quotation)
        .where(
            Quotation.business_id == business.id,
            Quotation.service_request_id == request.id,
        )
        .order_by(Quotation.created_at.desc(), Quotation.id.desc())
    ).first()
    if quotation is not None and quotation.quoted_duration_minutes is not None:
        return quotation.quoted_duration_minutes
    estimation = session.exec(
        select(Estimation)
        .where(
            Estimation.business_id == business.id,
            Estimation.service_request_id == request.id,
        )
        .order_by(Estimation.created_at.desc(), Estimation.id.desc())
    ).first()
    if estimation is not None and estimation.maximum_duration_minutes is not None:
        return estimation.maximum_duration_minutes
    return business.default_slot_minutes


def _ceil_local(value: datetime, step_minutes: int) -> datetime:
    midnight = datetime.combine(value.date(), time.min, tzinfo=ISTANBUL)
    elapsed = (value - midnight).total_seconds() / 60
    rounded = int((elapsed + step_minutes - 1) // step_minutes) * step_minutes
    return midnight + timedelta(minutes=rounded)


def _appointment_read(session: Session, appointment: Appointment) -> AppointmentRead:
    user = session.get(UserAccount, appointment.assigned_user_id)
    if user is None:
        raise TeklifosError(
            409,
            "APPOINTMENT_ASSIGNEE_MISSING",
            "Randevunun atanmış kullanıcısı bulunamadı.",
        )
    values = appointment.model_dump()
    values["starts_at"] = _as_utc(appointment.starts_at)
    values["ends_at"] = _as_utc(appointment.ends_at)
    return AppointmentRead(**values, assigned_user_name=user.display_name)


def _candidate_start(
    request: ServiceRequest,
    day: date,
    business: Business,
    now_local: datetime,
) -> datetime:
    start = datetime.combine(day, business.working_start_time, tzinfo=ISTANBUL)
    if day == now_local.date():
        start = max(start, now_local)
    if request.preferred_date == day and request.preferred_time is not None:
        preferred = datetime.combine(day, request.preferred_time, tzinfo=ISTANBUL)
        start = max(start, preferred)
    return _ceil_local(start, business.default_slot_minutes)


def _suggestions(
    session: Session,
    business: Business,
    request: ServiceRequest,
    assigned_user_id: UUID | None,
    *,
    now_utc: datetime,
) -> list[AppointmentSuggestionRead]:
    technicians = active_technicians(session, business.id)
    if assigned_user_id is not None:
        technicians = [
            item for item in technicians if item[0].user_id == assigned_user_id
        ]
        if not technicians:
            require_active_technician(session, business.id, assigned_user_id)
    if not technicians:
        raise TeklifosError(
            409,
            "NO_ACTIVE_TECHNICIAN",
            "Randevu için aktif yönetici veya servis çalışanı bulunmuyor.",
        )

    duration = _duration_minutes(session, business, request)
    now_local = _as_utc(now_utc).astimezone(ISTANBUL)
    start_day = now_local.date()
    if request.preferred_date is not None and request.preferred_date >= start_day:
        start_day = request.preferred_date
    horizon_end = datetime.combine(
        start_day + timedelta(days=SUGGESTION_DAYS),
        business.working_end_time,
        tzinfo=ISTANBUL,
    ).astimezone(UTC)
    existing = list(
        session.exec(
            select(Appointment).where(
                Appointment.business_id == business.id,
                Appointment.status == "scheduled",
                Appointment.starts_at < horizon_end,
            )
        ).all()
    )
    by_user: dict[UUID, list[tuple[datetime, datetime]]] = {}
    for appointment in existing:
        by_user.setdefault(appointment.assigned_user_id, []).append(
            (_as_utc(appointment.starts_at), _as_utc(appointment.ends_at))
        )

    candidates: list[AppointmentSuggestionRead] = []
    for day_offset in range(SUGGESTION_DAYS + 1):
        day = start_day + timedelta(days=day_offset)
        work_end = datetime.combine(
            day, business.working_end_time, tzinfo=ISTANBUL
        )
        for membership, user in technicians:
            candidate_local = _candidate_start(request, day, business, now_local)
            while candidate_local + timedelta(minutes=duration) <= work_end:
                starts_at = candidate_local.astimezone(UTC)
                ends_at = starts_at + timedelta(minutes=duration)
                busy = any(
                    _overlaps(starts_at, ends_at, occupied_start, occupied_end)
                    for occupied_start, occupied_end in by_user.get(
                        membership.user_id, []
                    )
                )
                if not busy:
                    candidates.append(
                        AppointmentSuggestionRead(
                            assigned_user_id=membership.user_id,
                            assigned_user_name=user.display_name,
                            starts_at=starts_at,
                            ends_at=ends_at,
                            duration_minutes=duration,
                        )
                    )
                candidate_local += timedelta(minutes=business.default_slot_minutes)
        candidates.sort(key=lambda item: (item.starts_at, item.assigned_user_name))
        if len(candidates) >= 3:
            return candidates[:3]
    return candidates[:3]


def suggest_appointments(
    session: Session,
    business_id: UUID,
    request_id: UUID,
    assigned_user_id: UUID | None,
    *,
    now_utc: datetime | None = None,
) -> list[AppointmentSuggestionRead]:
    business = session.get(Business, business_id)
    if business is None:
        raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
    request = read_service_request(session, business_id, request_id)
    if request.status != "APPROVED":
        raise TeklifosError(
            409,
            "APPROVED_REQUEST_REQUIRED",
            "Randevu önerisi için müşteri onayı gereklidir.",
        )
    return _suggestions(
        session,
        business,
        request,
        assigned_user_id,
        now_utc=now_utc or datetime.now(UTC),
    )


def create_appointment(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    payload: AppointmentCreate,
) -> AppointmentRead:
    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise TeklifosError(
                    404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı."
                )
            require_fresh_write_role(session, business_id, user_id)
            request = read_service_request(
                session, business_id, payload.service_request_id
            )
            if request.status != "APPROVED":
                raise TeklifosError(
                    409,
                    "APPROVED_REQUEST_REQUIRED",
                    "Randevu oluşturmak için müşteri onayı gereklidir.",
                )
            require_active_technician(
                session, business_id, payload.assigned_user_id
            )
            duration = _duration_minutes(session, business, request)
            starts_at = _as_utc(payload.starts_at)
            ends_at = starts_at + timedelta(minutes=duration)
            now_utc = datetime.now(UTC)
            if starts_at < now_utc:
                raise TeklifosError(
                    422,
                    "APPOINTMENT_IN_PAST",
                    "Geçmiş bir zamana randevu oluşturulamaz.",
                )
            start_local = starts_at.astimezone(ISTANBUL)
            end_local = ends_at.astimezone(ISTANBUL)
            work_start = datetime.combine(
                start_local.date(), business.working_start_time, tzinfo=ISTANBUL
            )
            work_end = datetime.combine(
                start_local.date(), business.working_end_time, tzinfo=ISTANBUL
            )
            if (
                start_local.date() != end_local.date()
                or start_local < work_start
                or end_local > work_end
            ):
                raise TeklifosError(
                    422,
                    "OUTSIDE_WORKING_HOURS",
                    "Randevu işletmenin çalışma saatleri içinde olmalıdır.",
                )
            conflict = session.exec(
                select(Appointment).where(
                    Appointment.business_id == business_id,
                    Appointment.assigned_user_id == payload.assigned_user_id,
                    Appointment.status == "scheduled",
                    Appointment.starts_at < ends_at,
                    Appointment.ends_at > starts_at,
                )
            ).first()
            if conflict is not None:
                alternatives = _suggestions(
                    session,
                    business,
                    request,
                    payload.assigned_user_id,
                    now_utc=now_utc,
                )
                raise TeklifosError(
                    409,
                    "APPOINTMENT_CONFLICT",
                    "Seçilen teknisyenin bu zaman aralığında başka randevusu var.",
                    {
                        "alternatives": [
                            item.model_dump(mode="json") for item in alternatives
                        ]
                    },
                )
            appointment = Appointment(
                business_id=business_id,
                service_request_id=request.id,
                assigned_user_id=payload.assigned_user_id,
                created_by_user_id=user_id,
                starts_at=starts_at,
                ends_at=ends_at,
                notes=payload.notes,
            )
            session.add(appointment)
            session.flush()
            ensure_work_order(
                session,
                request,
                payload.assigned_user_id,
                user_id,
            )
            apply_status_transition(
                session,
                request,
                user_id,
                "APPOINTMENT_SCHEDULED",
                "Randevu ve iş emri oluşturuldu.",
            )
            session.add(
                ActivityLog(
                    business_id=business_id,
                    actor_user_id=user_id,
                    action="teklifos.appointment.created",
                    entity_type="appointment",
                    entity_id=appointment.id,
                    details={
                        "service_request_id": str(request.id),
                        "assigned_user_id": str(payload.assigned_user_id),
                    },
                )
            )
            session.commit()
            session.refresh(appointment)
            return _appointment_read(session, appointment)
    except IntegrityError as exc:
        session.rollback()
        raise TeklifosError(
            409,
            "APPOINTMENT_CREATE_CONFLICT",
            "Randevu eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc


def list_appointments(
    session: Session, business_id: UUID, *, upcoming_only: bool
) -> list[AppointmentRead]:
    statement = select(Appointment).where(Appointment.business_id == business_id)
    if upcoming_only:
        statement = statement.where(
            Appointment.status == "scheduled",
            Appointment.ends_at >= datetime.now(UTC),
        )
    records = session.exec(
        statement.order_by(Appointment.starts_at, Appointment.id)
    ).all()
    return [_appointment_read(session, record) for record in records]


def read_appointment(
    session: Session, business_id: UUID, appointment_id: UUID
) -> AppointmentRead:
    appointment = session.exec(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.business_id == business_id,
        )
    ).first()
    if appointment is None:
        raise TeklifosError(404, "APPOINTMENT_NOT_FOUND", "Randevu bulunamadı.")
    return _appointment_read(session, appointment)
