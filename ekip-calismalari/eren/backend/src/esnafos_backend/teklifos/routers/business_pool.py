"""Business pool assignment endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status, Header
from sqlmodel import select, col, and_, text
from datetime import datetime, timezone
import json

from ...dependencies import SessionDep, WorkspaceDep, require_editor
from ..models import Customer, ServiceRequest, AssignmentHistory
from ..schemas import ServiceRequestRead, PoolRequestRead

router = APIRouter(
    prefix="/api/v1/pool",
    tags=["teklifos-business-pool"],
)

IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
]

@router.get("", response_model=list[PoolRequestRead])
def list_pool_requests(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[dict]:
    # Return masked pool requests
    statement = (
        select(ServiceRequest)
        .where(
            and_(
                ServiceRequest.assignment_mode == "POOL",
                ServiceRequest.pool_status == "OPEN",
                ServiceRequest.assigned_business_id == None
            )
        )
        .order_by(col(ServiceRequest.created_at).desc())
        .limit(limit)
        .offset(offset)
    )
    requests = session.exec(statement).all()
    
    # Mask sensitive data
    results = []
    for req in requests:
        # Resolve customer location if possible
        customer = session.get(Customer, req.requester_customer_id) if req.requester_customer_id else None
        location = f"{customer.city}/{customer.district}" if customer and customer.city else "Belirtilmemiş"
        
        results.append({
            "id": req.id,
            "fault_category": req.fault_category,
            "device_type": req.device_type,
            "brand": req.brand,
            "model": req.model,
            "short_description": req.customer_description[:100] + "..." if len(req.customer_description) > 100 else req.customer_description,
            "location": location,
            "created_at": req.created_at,
            "tracking_code": req.tracking_code,
        })
    return results


@router.post("/{request_id}/claim", response_model=ServiceRequestRead)
def claim_pool_request(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    idempotency_key: IdempotencyKey,
) -> ServiceRequestRead:
    require_editor(context)
    now = datetime.now(timezone.utc)
    
    # Fetch request first to get requester_customer_id
    req = session.get(ServiceRequest, request_id)
    if not req or req.assignment_mode != "POOL":
        raise HTTPException(status_code=404, detail="Havuz talebi bulunamadı.")
    if req.pool_status != "OPEN":
        raise HTTPException(status_code=409, detail="Talep zaten alınmış veya iptal edilmiş.")
        
    global_customer = session.get(Customer, req.requester_customer_id)
    if not global_customer:
        raise HTTPException(status_code=404, detail="Müşteri bulunamadı.")
        
    # Check if a tenant customer already exists for this business and this user
    tenant_customer = session.exec(
        select(Customer).where(
            and_(Customer.user_id == global_customer.user_id, Customer.business_id == context.business_id)
        )
    ).first()
    
    if not tenant_customer:
        tenant_customer = Customer(
            user_id=global_customer.user_id,
            business_id=context.business_id,
            full_name=global_customer.full_name,
            phone=global_customer.phone,
            city=global_customer.city,
            district=global_customer.district
        )
        session.add(tenant_customer)
        session.flush()

    # Atomic UPDATE with SQLite
    stmt = text("""
        UPDATE service_requests
        SET assigned_business_id = :business_id,
            business_id = :business_id,
            customer_id = :customer_id,
            pool_status = 'CLAIMED',
            claimed_at = :now
        WHERE id = :request_id
          AND assignment_mode = 'POOL'
          AND pool_status = 'OPEN'
          AND assigned_business_id IS NULL
    """)
    
    result = session.execute(stmt, {
        "business_id": str(context.business_id).replace("-", ""),
        "customer_id": str(tenant_customer.id).replace("-", ""),
        "now": now,
        "request_id": str(request_id).replace("-", "")
    })
    
    if result.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=409, detail="Bu talep başka bir işletme tarafından alınmış.")
        
    # Add history
    history = AssignmentHistory(
        service_request_id=request_id,
        customer_id=global_customer.id,
        new_business_id=context.business_id,
        action="CLAIMED",
    )
    session.add(history)
    
    from ..notifications.outbox import add_notification_outbox
    # Notify customer
    add_notification_outbox(
        session,
        idempotency_key=f"req_claimed_{request_id}_{context.business_id}",
        event_type="REQUEST_CLAIMED",
        recipient_customer_id=tenant_customer.id,
        data={"request_id": str(request_id), "business_id": str(context.business_id)},
    )
    
    session.commit()
    
    # Reload request
    session.expire_all()
    claimed_request = session.get(ServiceRequest, request_id)
    return ServiceRequestRead.model_validate(claimed_request)
