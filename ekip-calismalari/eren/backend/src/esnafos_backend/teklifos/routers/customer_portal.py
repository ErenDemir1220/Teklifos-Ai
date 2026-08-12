"""Customer portal endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select, col, and_
from sqlalchemy import or_

from ...dependencies import CurrentUserDep, SessionDep
from ...models import Business, BusinessSubscription
from ..models import Customer, ServiceRequest, AssignmentHistory
from ..schemas import (
    CustomerRead,
    CustomerUpdate,
    ServiceRequestCreate,
    ServiceRequestRead,
    BusinessReadPublic,
)
from ..domain import ServiceRequestStatus

router = APIRouter(
    prefix="/api/v1/customer",
    tags=["customer-portal"],
)

def require_customer_profile(session: SessionDep, user_id: UUID) -> Customer:
    customer = session.exec(
        select(Customer).where(
            and_(Customer.user_id == user_id, Customer.business_id == None)
        )
    ).first()
    if not customer:
        raise HTTPException(status_code=403, detail="Müşteri profili bulunamadı.")
    return customer


@router.get("/profile", response_model=CustomerRead)
def get_customer_profile(
    session: SessionDep,
    user: CurrentUserDep,
) -> CustomerRead:
    return CustomerRead.model_validate(require_customer_profile(session, user.id))


@router.put("/profile", response_model=CustomerRead)
def update_customer_profile(
    payload: CustomerUpdate,
    session: SessionDep,
    user: CurrentUserDep,
) -> CustomerRead:
    customer = require_customer_profile(session, user.id)
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(customer, key, value)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return CustomerRead.model_validate(customer)


@router.get("/businesses", response_model=list[BusinessReadPublic])
def list_active_businesses(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[dict]:
    # Return basic info of active businesses
    statement = (
        select(Business.id, Business.name, Business.sector, Business.city)
        .join(BusinessSubscription)
        .where(BusinessSubscription.status == "active")
        .limit(limit)
        .offset(offset)
    )
    results = session.exec(statement).all()
    return [{"id": row[0], "name": row[1], "sector": row[2], "city": row[3]} for row in results]


@router.post("/service-requests", response_model=ServiceRequestRead, status_code=status.HTTP_201_CREATED)
def create_service_request(
    payload: ServiceRequestCreate,
    session: SessionDep,
    user: CurrentUserDep,
) -> ServiceRequestRead:
    customer = require_customer_profile(session, user.id)
    
    request = ServiceRequest(
        device_type=payload.device_type.value,
        brand=payload.brand,
        model=payload.model,
        serial_number=payload.serial_number,
        fault_category=payload.fault_category.value,
        customer_description=payload.customer_description,
        device_operational=payload.device_operational,
        touchscreen_operational=payload.touchscreen_operational,
        charging_operational=payload.charging_operational,
        data_loss_risk=payload.data_loss_risk,
        liquid_contact=payload.liquid_contact,
        battery_swelling=payload.battery_swelling,
        overheating=payload.overheating,
        burning_smell=payload.burning_smell,
        electrical_hazard=payload.electrical_hazard,
        damage_visible_by_user=payload.damage_visible_by_user,
        preferred_date=payload.preferred_date,
        preferred_time=payload.preferred_time,
        urgent_requested=payload.urgent_requested,
        requester_customer_id=customer.id,
        assignment_mode=payload.assignment_mode,
        status=ServiceRequestStatus.NEW.value,
        tracking_code=uuid4().hex[:10].upper(),
    )
    
    if payload.assignment_mode == "DIRECT":
        if not payload.requested_business_id:
            raise HTTPException(status_code=422, detail="Doğrudan atamada işletme seçilmelidir.")
        request.requested_business_id = payload.requested_business_id
        request.assigned_business_id = payload.requested_business_id
        request.business_id = payload.requested_business_id
        request.pool_status = "NOT_POOLED"
        
        # Ensure a tenant-bound customer exists for this business
        tenant_customer = session.exec(
            select(Customer).where(
                and_(Customer.user_id == user.id, Customer.business_id == payload.requested_business_id)
            )
        ).first()
        if not tenant_customer:
            tenant_customer = Customer(
                user_id=user.id,
                business_id=payload.requested_business_id,
                full_name=customer.full_name,
                phone=customer.phone,
                city=customer.city,
                district=customer.district
            )
            session.add(tenant_customer)
            session.flush()
            
        request.customer_id = tenant_customer.id
    else:
        request.pool_status = "OPEN"
        request.requested_business_id = None
        request.assigned_business_id = None
        request.business_id = None
        request.customer_id = None
        
    session.add(request)
    session.flush()
    
    # Audit logging
    history = AssignmentHistory(
        service_request_id=request.id,
        customer_id=customer.id,
        new_business_id=request.assigned_business_id,
        action="CREATED_" + payload.assignment_mode,
    )
    session.add(history)
    
    from ..notifications.outbox import add_notification_outbox
    
    # Notification
    add_notification_outbox(
        session,
        idempotency_key=f"req_create_{request.id}",
        event_type="REQUEST_CREATED_DIRECT" if payload.assignment_mode == "DIRECT" else "REQUEST_CREATED_IN_POOL",
        recipient_customer_id=customer.id,
        data={"request_id": str(request.id)},
    )
    
    session.commit()
    session.refresh(request)
    return ServiceRequestRead.model_validate(request)


@router.get("/service-requests", response_model=list[ServiceRequestRead])
def list_service_requests(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[ServiceRequestRead]:
    customer = require_customer_profile(session, user.id)
    statement = (
        select(ServiceRequest)
        .where(ServiceRequest.requester_customer_id == customer.id)
        .order_by(col(ServiceRequest.created_at).desc())
        .limit(limit)
        .offset(offset)
    )
    requests = session.exec(statement).all()
    return [ServiceRequestRead.model_validate(req) for req in requests]


@router.get("/service-requests/{request_id}", response_model=ServiceRequestRead)
def get_service_request(
    request_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
) -> ServiceRequestRead:
    customer = require_customer_profile(session, user.id)
    request = session.get(ServiceRequest, request_id)
    if not request or request.requester_customer_id != customer.id:
        raise HTTPException(status_code=404, detail="Talep bulunamadı.")
    return ServiceRequestRead.model_validate(request)


@router.delete("/service-requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_service_request(
    request_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
) -> None:
    customer = require_customer_profile(session, user.id)
    request = session.get(ServiceRequest, request_id)
    if not request or request.requester_customer_id != customer.id:
        raise HTTPException(status_code=404, detail="Talep bulunamadı.")
    
    if request.status not in (ServiceRequestStatus.NEW.value, ServiceRequestStatus.ANALYZED.value):
        raise HTTPException(status_code=400, detail="Bu aşamada talep iptal edilemez.")
        
    request.status = ServiceRequestStatus.CANCELLED.value
    if request.pool_status == "OPEN":
        request.pool_status = "CANCELLED"
        
    history = AssignmentHistory(
        service_request_id=request.id,
        customer_id=customer.id,
        action="CANCELLED_BY_CUSTOMER",
    )
    session.add(history)
    session.add(request)
    session.flush()

    from ..notifications.outbox import add_notification_outbox
    add_notification_outbox(
        session,
        idempotency_key=f"req_cancel_{request.id}",
        event_type="REQUEST_CANCELLED",
        recipient_customer_id=customer.id,
        data={"request_id": str(request.id)},
    )
    
    session.commit()
