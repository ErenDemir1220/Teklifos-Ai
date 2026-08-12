"""Service-request endpoints for the active TEKLİFOS workspace."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response, status

from pydantic import BaseModel

from ...dependencies import SessionDep, WorkspaceDep, require_editor
from ..errors import TeklifosRoute
from ..schemas import (
    ServiceRequestCreate,
    ServiceRequestRead,
    ServiceRequestUpdate,
)
from ..services import (
    create_service_request,
    read_service_request,
    read_service_request_by_public_token,
    read_service_requests,
    update_service_request,
)

router = APIRouter(
    prefix="/api/v1/service-requests",
    tags=["teklifos-service-requests"],
    route_class=TeklifosRoute,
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


@router.post(
    "",
    response_model=ServiceRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def create_service_request_endpoint(
    payload: ServiceRequestCreate,
    session: SessionDep,
    context: WorkspaceDep,
    response: Response,
    idempotency_key: IdempotencyKey,
) -> ServiceRequestRead:
    require_editor(context)
    request, replayed = create_service_request(
        session,
        context.business_id,
        context.user_id,
        payload,
        idempotency_key,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return request


@router.get("", response_model=list[ServiceRequestRead])
def list_service_requests_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[ServiceRequestRead]:
    return [
        ServiceRequestRead.model_validate(request)
        for request in read_service_requests(
            session, context.business_id, limit, offset
        )
    ]


class ServiceRequestResolveResult(BaseModel):
    request_id: UUID


@router.get("/resolve/{public_token}", response_model=ServiceRequestResolveResult)
def resolve_service_request_endpoint(
    public_token: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceRequestResolveResult:
    request = read_service_request_by_public_token(
        session, context.business_id, public_token
    )
    return ServiceRequestResolveResult(request_id=request.id)


@router.get("/{request_id}", response_model=ServiceRequestRead)
def read_service_request_endpoint(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceRequestRead:
    return ServiceRequestRead.model_validate(
        read_service_request(session, context.business_id, request_id)
    )


@router.patch("/{request_id}", response_model=ServiceRequestRead)
def update_service_request_endpoint(
    request_id: UUID,
    payload: ServiceRequestUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceRequestRead:
    require_editor(context)
    return ServiceRequestRead.model_validate(
        update_service_request(
            session,
            context.business_id,
            context.user_id,
            request_id,
            payload,
        )
    )
