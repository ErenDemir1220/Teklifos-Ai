"""Tenant-scoped operational dashboard queries for TEKLIFOS."""

from __future__ import annotations

from datetime import datetime, time, timezone
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from ..models import UserAccount
from .models import Appointment, Customer, Quotation, ServiceRequest, WorkOrder
from .schemas import (
    DashboardAppointmentRead,
    DashboardSummaryRead,
    DashboardTodayRead,
    ServiceRequestRead,
)

ISTANBUL = ZoneInfo("Europe/Istanbul")
UTC = timezone.utc
MONEY_ZERO = Decimal("0.00")


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _day_bounds(now_utc: datetime) -> tuple[datetime, datetime]:
    local_day = _as_utc(now_utc).astimezone(ISTANBUL).date()
    start = datetime.combine(local_day, time.min, tzinfo=ISTANBUL).astimezone(UTC)
    end = datetime.combine(local_day, time.max, tzinfo=ISTANBUL).astimezone(UTC)
    return start, end


def _in_range(value: datetime | None, start: datetime, end: datetime) -> bool:
    return value is not None and start <= _as_utc(value) <= end


def read_dashboard_summary(
    session: Session,
    business_id: UUID,
    *,
    now_utc: datetime | None = None,
) -> DashboardSummaryRead:
    now = _as_utc(now_utc or datetime.now(UTC))
    day_start, day_end = _day_bounds(now)
    requests = list(
        session.exec(
            select(ServiceRequest).where(ServiceRequest.business_id == business_id)
        ).all()
    )
    appointments = list(
        session.exec(
            select(Appointment).where(Appointment.business_id == business_id)
        ).all()
    )
    work_orders = list(
        session.exec(
            select(WorkOrder).where(WorkOrder.business_id == business_id)
        ).all()
    )

    actual_records = [
        order
        for order in work_orders
        if order.status == "COMPLETED"
        and order.actual_price is not None
        and _in_range(order.completed_at, day_start, day_end)
    ]
    actual_revenue = sum(
        ((order.actual_price or MONEY_ZERO) for order in actual_records),
        MONEY_ZERO,
    ).quantize(MONEY_ZERO)

    today_scheduled_request_ids = {
        appointment.service_request_id
        for appointment in appointments
        if appointment.status == "scheduled"
        and _in_range(appointment.starts_at, day_start, day_end)
    }
    quotations = list(
        session.exec(
            select(Quotation).where(
                Quotation.business_id == business_id,
                Quotation.service_request_id.in_(today_scheduled_request_ids),
            )
        ).all()
    ) if today_scheduled_request_ids else []
    latest_quotations: dict[UUID, Quotation] = {}
    for quotation in sorted(
        quotations,
        key=lambda item: (_as_utc(item.created_at), str(item.id)),
        reverse=True,
    ):
        latest_quotations.setdefault(quotation.service_request_id, quotation)
    estimated_revenue = sum(
        (
            quotation.quoted_price
            for quotation in latest_quotations.values()
            if quotation.quoted_price is not None
        ),
        MONEY_ZERO,
    ).quantize(MONEY_ZERO)

    if actual_records:
        revenue_kind = "actual"
        revenue_amount = actual_revenue
    elif estimated_revenue > 0:
        revenue_kind = "estimated"
        revenue_amount = estimated_revenue
    else:
        revenue_kind = "none"
        revenue_amount = MONEY_ZERO

    return DashboardSummaryRead(
        today_appointments=sum(
            1
            for item in appointments
            if item.status != "cancelled"
            and _in_range(item.starts_at, day_start, day_end)
        ),
        pending_requests=sum(
            1 for item in requests if item.status in {"NEW", "ANALYZED"}
        ),
        quotations_sent=sum(
            1
            for item in requests
            if item.status in {"QUOTATION_CREATED", "WAITING_CUSTOMER_APPROVAL"}
        ),
        in_progress_jobs=sum(
            1
            for item in work_orders
            if item.status in {"IN_PROGRESS", "WAITING_FOR_PART"}
        ),
        completed_jobs=sum(1 for item in work_orders if item.status == "COMPLETED"),
        today_completed_jobs=len(actual_records),
        revenue_amount=revenue_amount,
        revenue_kind=revenue_kind,
        today_actual_revenue=actual_revenue,
        today_estimated_revenue=estimated_revenue,
    )


def read_recent_requests(
    session: Session,
    business_id: UUID,
    *,
    limit: int,
) -> list[ServiceRequestRead]:
    records = session.exec(
        select(ServiceRequest)
        .where(ServiceRequest.business_id == business_id)
        .order_by(ServiceRequest.created_at.desc(), ServiceRequest.id.desc())
        .limit(limit)
    ).all()
    return [ServiceRequestRead.model_validate(record) for record in records]


def read_dashboard_today(
    session: Session,
    business_id: UUID,
    *,
    now_utc: datetime | None = None,
    limit: int = 5,
) -> DashboardTodayRead:
    now = _as_utc(now_utc or datetime.now(UTC))
    appointments = list(
        session.exec(
            select(Appointment)
            .where(
                Appointment.business_id == business_id,
                Appointment.status == "scheduled",
                Appointment.ends_at >= now,
            )
            .order_by(Appointment.starts_at, Appointment.id)
            .limit(limit)
        ).all()
    )
    request_ids = {item.service_request_id for item in appointments}
    requests_by_id = {
        item.id: item
        for item in session.exec(
            select(ServiceRequest).where(
                ServiceRequest.business_id == business_id,
                ServiceRequest.id.in_(request_ids),
            )
        ).all()
    } if request_ids else {}
    customer_ids = {item.customer_id for item in requests_by_id.values()}
    customers_by_id = {
        item.id: item
        for item in session.exec(
            select(Customer).where(
                Customer.business_id == business_id,
                Customer.id.in_(customer_ids),
            )
        ).all()
    } if customer_ids else {}
    user_ids = {item.assigned_user_id for item in appointments}
    users_by_id = {
        item.id: item
        for item in session.exec(
            select(UserAccount).where(UserAccount.id.in_(user_ids))
        ).all()
    } if user_ids else {}

    response: list[DashboardAppointmentRead] = []
    for appointment in appointments:
        request = requests_by_id.get(appointment.service_request_id)
        user = users_by_id.get(appointment.assigned_user_id)
        customer = customers_by_id.get(request.customer_id) if request else None
        if request is None or user is None or customer is None:
            continue
        response.append(
            DashboardAppointmentRead(
                id=appointment.id,
                service_request_id=request.id,
                tracking_code=request.tracking_code,
                customer_name=customer.full_name,
                device_name=" ".join(
                    part for part in (request.brand, request.model) if part
                ) or request.device_type,
                assigned_user_name=user.display_name,
                starts_at=_as_utc(appointment.starts_at),
                ends_at=_as_utc(appointment.ends_at),
                status=appointment.status,
            )
        )
    return DashboardTodayRead(upcoming_appointments=response)
