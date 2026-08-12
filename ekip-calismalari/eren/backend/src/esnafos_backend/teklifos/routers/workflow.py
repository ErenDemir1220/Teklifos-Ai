"""Central status, appointment, and work-order endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, status

from ...dependencies import SessionDep, WorkspaceDep, require_editor
from ..errors import TeklifosRoute
from ..scheduling import (
    create_appointment,
    list_appointments,
    read_appointment,
    suggest_appointments,
)
from ..schemas import (
    AppointmentCreate,
    AppointmentRead,
    AppointmentSuggestionRead,
    AppointmentSuggestionRequest,
    ServiceRequestRead,
    ServiceRequestStatusUpdate,
    StatusHistoryRead,
    StatusTransitionResponse,
    WorkOrderCreate,
    WorkOrderRead,
    WorkOrderUpdate,
)
from ..status_service import list_status_history, transition_service_request
from ..work_orders import (
    create_work_order,
    list_work_orders,
    read_work_order_response,
    update_work_order,
)

request_workflow_router = APIRouter(
    prefix="/api/v1/service-requests/{request_id}",
    tags=["teklifos-workflow"],
    route_class=TeklifosRoute,
)
appointment_router = APIRouter(
    prefix="/api/v1/appointments",
    tags=["teklifos-appointments"],
    route_class=TeklifosRoute,
)
work_order_router = APIRouter(
    prefix="/api/v1/work-orders",
    tags=["teklifos-work-orders"],
    route_class=TeklifosRoute,
)


from fastapi import BackgroundTasks

@request_workflow_router.patch("/status", response_model=StatusTransitionResponse)
def update_request_status_endpoint(
    request_id: UUID,
    payload: ServiceRequestStatusUpdate,
    session: SessionDep,
    context: WorkspaceDep,
    background_tasks: BackgroundTasks,
) -> StatusTransitionResponse:
    require_editor(context)
    from ..notifications.service import claim_and_process_notification
    
    response, outbox_id = transition_service_request(
        session,
        context.business_id,
        context.user_id,
        request_id,
        payload.status,
        payload.note,
    )
    
    if outbox_id is not None:
        background_tasks.add_task(claim_and_process_notification, outbox_id)
        
    return response


@request_workflow_router.get(
    "/status-history", response_model=list[StatusHistoryRead]
)
def list_request_status_history_endpoint(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[StatusHistoryRead]:
    return list_status_history(session, context.business_id, request_id)


@appointment_router.post(
    "/suggestions", response_model=list[AppointmentSuggestionRead]
)
def suggest_appointments_endpoint(
    payload: AppointmentSuggestionRequest,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[AppointmentSuggestionRead]:
    return suggest_appointments(
        session,
        context.business_id,
        payload.service_request_id,
        payload.assigned_user_id,
    )


@appointment_router.post(
    "", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED
)
def create_appointment_endpoint(
    payload: AppointmentCreate,
    session: SessionDep,
    context: WorkspaceDep,
) -> AppointmentRead:
    require_editor(context)
    return create_appointment(
        session,
        context.business_id,
        context.user_id,
        payload,
    )


@appointment_router.get("", response_model=list[AppointmentRead])
def list_appointments_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    upcoming_only: bool = Query(default=False),
) -> list[AppointmentRead]:
    return list_appointments(
        session,
        context.business_id,
        upcoming_only=upcoming_only,
    )


@appointment_router.get("/{appointment_id}", response_model=AppointmentRead)
def read_appointment_endpoint(
    appointment_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> AppointmentRead:
    return read_appointment(session, context.business_id, appointment_id)


@work_order_router.post(
    "", response_model=WorkOrderRead, status_code=status.HTTP_201_CREATED
)
def create_work_order_endpoint(
    payload: WorkOrderCreate,
    session: SessionDep,
    context: WorkspaceDep,
) -> WorkOrderRead:
    require_editor(context)
    return create_work_order(
        session,
        context.business_id,
        context.user_id,
        payload,
    )


@work_order_router.get("", response_model=list[WorkOrderRead])
def list_work_orders_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
) -> list[WorkOrderRead]:
    return list_work_orders(session, context.business_id)


@work_order_router.get("/{work_order_id}", response_model=WorkOrderRead)
def read_work_order_endpoint(
    work_order_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> WorkOrderRead:
    return read_work_order_response(
        session,
        context.business_id,
        work_order_id,
    )


@work_order_router.patch("/{work_order_id}", response_model=WorkOrderRead)
def update_work_order_endpoint(
    work_order_id: UUID,
    payload: WorkOrderUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> WorkOrderRead:
    require_editor(context)
    return update_work_order(
        session,
        context.business_id,
        context.user_id,
        work_order_id,
        payload,
    )
