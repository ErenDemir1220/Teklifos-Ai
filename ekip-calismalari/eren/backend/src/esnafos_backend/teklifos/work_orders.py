"""Tenant-bound work-order creation, reading, and actual-value updates."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Session, select

from ..models import ActivityLog, UserAccount
from ..workspace_transactions import workspace_write_lock
from .errors import TeklifosError
from .models import ServiceRequest, WorkOrder
from .permissions import require_fresh_write_role
from .schemas import WorkOrderCreate, WorkOrderRead, WorkOrderUpdate
from .services import read_service_request
from .workflow_members import require_active_technician


def _work_order_read(session: Session, work_order: WorkOrder) -> WorkOrderRead:
    user = session.get(UserAccount, work_order.assigned_user_id)
    if user is None:
        raise TeklifosError(
            409,
            "WORK_ORDER_ASSIGNEE_MISSING",
            "İş emrinin atanmış kullanıcısı bulunamadı.",
        )
    return WorkOrderRead(
        **work_order.model_dump(),
        assigned_user_name=user.display_name,
    )


def ensure_work_order(
    session: Session,
    request: ServiceRequest,
    assigned_user_id: UUID,
    actor_user_id: UUID,
    notes: str | None = None,
) -> WorkOrder:
    existing = session.exec(
        select(WorkOrder).where(
            WorkOrder.business_id == request.business_id,
            WorkOrder.service_request_id == request.id,
        )
    ).first()
    if existing is not None:
        return existing
    require_active_technician(session, request.business_id, assigned_user_id)
    work_order = WorkOrder(
        business_id=request.business_id,
        service_request_id=request.id,
        assigned_user_id=assigned_user_id,
        created_by_user_id=actor_user_id,
        updated_by_user_id=actor_user_id,
        priority="urgent" if request.urgent_requested else "normal",
        status=request.status,
        notes=notes,
    )
    session.add(work_order)
    session.flush()
    session.add(
        ActivityLog(
            business_id=request.business_id,
            actor_user_id=actor_user_id,
            action="teklifos.work_order.created",
            entity_type="work_order",
            entity_id=work_order.id,
            details={"service_request_id": str(request.id)},
        )
    )
    return work_order


def create_work_order(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    payload: WorkOrderCreate,
) -> WorkOrderRead:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        require_fresh_write_role(session, business_id, user_id)
        request = read_service_request(session, business_id, payload.service_request_id)
        if request.status != "APPROVED":
            raise TeklifosError(
                409,
                "APPROVED_REQUEST_REQUIRED",
                "İş emri oluşturmak için müşteri onayı gereklidir.",
            )
        work_order = ensure_work_order(
            session,
            request,
            payload.assigned_user_id,
            user_id,
            payload.notes,
        )
        session.commit()
        session.refresh(work_order)
        return _work_order_read(session, work_order)


def list_work_orders(session: Session, business_id: UUID) -> list[WorkOrderRead]:
    records = session.exec(
        select(WorkOrder)
        .where(WorkOrder.business_id == business_id)
        .order_by(WorkOrder.created_at.desc(), WorkOrder.id.desc())
    ).all()
    return [_work_order_read(session, record) for record in records]


def read_work_order(
    session: Session, business_id: UUID, work_order_id: UUID
) -> WorkOrder:
    work_order = session.exec(
        select(WorkOrder).where(
            WorkOrder.id == work_order_id,
            WorkOrder.business_id == business_id,
        )
    ).first()
    if work_order is None:
        raise TeklifosError(404, "WORK_ORDER_NOT_FOUND", "İş emri bulunamadı.")
    return work_order


def read_work_order_response(
    session: Session, business_id: UUID, work_order_id: UUID
) -> WorkOrderRead:
    return _work_order_read(
        session,
        read_work_order(session, business_id, work_order_id),
    )


def update_work_order(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    work_order_id: UUID,
    payload: WorkOrderUpdate,
) -> WorkOrderRead:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        require_fresh_write_role(session, business_id, user_id)
        work_order = read_work_order(session, business_id, work_order_id)
        changes = payload.model_dump(exclude_unset=True)
        assigned_user_id = changes.get("assigned_user_id")
        if assigned_user_id is not None:
            require_active_technician(session, business_id, assigned_user_id)
        work_order.sqlmodel_update(changes)
        work_order.updated_by_user_id = user_id
        work_order.updated_at = datetime.now(timezone.utc)
        session.add(work_order)
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.work_order.updated",
                entity_type="work_order",
                entity_id=work_order.id,
                details={"changed_fields": sorted(payload.model_fields_set)},
            )
        )
        session.commit()
        session.refresh(work_order)
        return _work_order_read(session, work_order)
