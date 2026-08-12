"""Customer endpoints for the active TEKLİFOS workspace."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response, status

from ...dependencies import SessionDep, WorkspaceDep, require_editor
from ..errors import TeklifosRoute
from ..schemas import CustomerCreate, CustomerRead, CustomerUpdate
from ..services import create_customer, read_customer, read_customers, update_customer

router = APIRouter(
    prefix="/api/v1/customers",
    tags=["teklifos-customers"],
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


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer_endpoint(
    payload: CustomerCreate,
    session: SessionDep,
    context: WorkspaceDep,
    response: Response,
    idempotency_key: IdempotencyKey,
) -> CustomerRead:
    require_editor(context)
    customer, replayed = create_customer(
        session,
        context.business_id,
        context.user_id,
        payload,
        idempotency_key,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return customer


@router.get("", response_model=list[CustomerRead])
def list_customers_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[CustomerRead]:
    return [
        CustomerRead.model_validate(customer)
        for customer in read_customers(session, context.business_id, limit, offset)
    ]


@router.get("/{customer_id}", response_model=CustomerRead)
def read_customer_endpoint(
    customer_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> CustomerRead:
    return CustomerRead.model_validate(
        read_customer(session, context.business_id, customer_id)
    )


@router.patch("/{customer_id}", response_model=CustomerRead)
def update_customer_endpoint(
    customer_id: UUID,
    payload: CustomerUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> CustomerRead:
    require_editor(context)
    return CustomerRead.model_validate(
        update_customer(
            session,
            context.business_id,
            context.user_id,
            customer_id,
            payload,
        )
    )
