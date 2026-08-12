"""Rule-based estimation and editable quotation endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Response, status

from ...dependencies import (
    CurrentUserDep,
    SessionDep,
    WorkspaceDep,
    require_ai_access,
    require_editor,
)
from ..errors import TeklifosRoute
from ..estimation_service import create_estimation, list_estimations
from ..quotation import (
    create_quotation,
    list_quotations,
    read_quotation,
    update_quotation,
)
from ..schemas import (
    EstimationRead,
    QuotationCreate,
    QuotationRead,
    QuotationUpdate,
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

request_router = APIRouter(
    prefix="/api/v1/service-requests/{request_id}",
    tags=["teklifos-estimations-quotations"],
    route_class=TeklifosRoute,
)
quotation_router = APIRouter(
    prefix="/api/v1/quotations",
    tags=["teklifos-estimations-quotations"],
    route_class=TeklifosRoute,
)


@request_router.post(
    "/analyze",
    response_model=EstimationRead,
    status_code=status.HTTP_201_CREATED,
)
def analyze_service_request_endpoint(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
    response: Response,
    idempotency_key: IdempotencyKey,
) -> EstimationRead:
    require_editor(context)
    require_ai_access(context, user, session)
    estimation, replayed = create_estimation(
        session,
        context.business_id,
        context.user_id,
        request_id,
        idempotency_key,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return estimation


@request_router.get("/estimations", response_model=list[EstimationRead])
def list_estimations_endpoint(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[EstimationRead]:
    return [
        EstimationRead.model_validate(estimation)
        for estimation in list_estimations(
            session,
            context.business_id,
            request_id,
        )
    ]


@request_router.post(
    "/quotations",
    response_model=QuotationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_quotation_endpoint(
    request_id: UUID,
    payload: QuotationCreate,
    session: SessionDep,
    context: WorkspaceDep,
    response: Response,
    idempotency_key: IdempotencyKey,
) -> QuotationRead:
    require_editor(context)
    quotation, replayed = create_quotation(
        session,
        context.business_id,
        context.user_id,
        request_id,
        payload.estimation_id,
        idempotency_key,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return quotation


@request_router.get("/quotations", response_model=list[QuotationRead])
def list_quotations_endpoint(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[QuotationRead]:
    return [
        QuotationRead.model_validate(quotation)
        for quotation in list_quotations(
            session,
            context.business_id,
            request_id,
        )
    ]


@quotation_router.get("/{quotation_id}", response_model=QuotationRead)
def read_quotation_endpoint(
    quotation_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> QuotationRead:
    return QuotationRead.model_validate(
        read_quotation(session, context.business_id, quotation_id)
    )


@quotation_router.patch("/{quotation_id}", response_model=QuotationRead)
def update_quotation_endpoint(
    quotation_id: UUID,
    payload: QuotationUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> QuotationRead:
    require_editor(context)
    return QuotationRead.model_validate(
        update_quotation(
            session,
            context.business_id,
            context.user_id,
            quotation_id,
            payload,
        )
    )
