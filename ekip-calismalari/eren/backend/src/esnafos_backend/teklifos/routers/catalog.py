"""Service catalog endpoints for the active TEKLIFOS workspace."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from ...dependencies import SessionDep, WorkspaceDep, require_admin
from ..catalog_service import (
    create_catalog_item,
    deactivate_catalog_item,
    list_catalog,
    read_catalog_item,
    seed_default_catalog,
    update_catalog_item,
)
from ..errors import TeklifosRoute
from ..schemas import (
    ServiceCatalogCreate,
    ServiceCatalogRead,
    ServiceCatalogUpdate,
)

router = APIRouter(
    prefix="/api/v1/service-catalog",
    tags=["teklifos-service-catalog"],
    route_class=TeklifosRoute,
)


@router.get("", response_model=list[ServiceCatalogRead])
def list_catalog_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    include_inactive: bool = Query(default=False),
) -> list[ServiceCatalogRead]:
    return [
        ServiceCatalogRead.model_validate(item)
        for item in list_catalog(
            session,
            context.business_id,
            include_inactive=include_inactive,
        )
    ]


@router.post("", response_model=ServiceCatalogRead, status_code=status.HTTP_201_CREATED)
def create_catalog_endpoint(
    payload: ServiceCatalogCreate,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceCatalogRead:
    require_admin(context)
    return ServiceCatalogRead.model_validate(
        create_catalog_item(
            session,
            context.business_id,
            context.user_id,
            payload,
        )
    )


@router.post("/seed-defaults", response_model=list[ServiceCatalogRead])
def seed_catalog_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
) -> list[ServiceCatalogRead]:
    require_admin(context)
    return [
        ServiceCatalogRead.model_validate(item)
        for item in seed_default_catalog(
            session,
            context.business_id,
            context.user_id,
        )
    ]


@router.get("/{item_id}", response_model=ServiceCatalogRead)
def read_catalog_endpoint(
    item_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceCatalogRead:
    return ServiceCatalogRead.model_validate(
        read_catalog_item(session, context.business_id, item_id)
    )


@router.patch("/{item_id}", response_model=ServiceCatalogRead)
def update_catalog_endpoint(
    item_id: UUID,
    payload: ServiceCatalogUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> ServiceCatalogRead:
    require_admin(context)
    return ServiceCatalogRead.model_validate(
        update_catalog_item(
            session,
            context.business_id,
            context.user_id,
            item_id,
            payload,
        )
    )


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_catalog_endpoint(
    item_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> Response:
    require_admin(context)
    deactivate_catalog_item(
        session,
        context.business_id,
        context.user_id,
        item_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
