"""Read-only operational dashboard endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from ...dependencies import SessionDep, WorkspaceDep
from ..dashboard_service import (
    read_dashboard_summary,
    read_dashboard_today,
    read_recent_requests,
)
from ..errors import TeklifosRoute
from ..schemas import DashboardSummaryRead, DashboardTodayRead, ServiceRequestRead

router = APIRouter(
    prefix="/api/v1/dashboard",
    tags=["teklifos-dashboard"],
    route_class=TeklifosRoute,
)


@router.get("/summary", response_model=DashboardSummaryRead)
def dashboard_summary_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
) -> DashboardSummaryRead:
    return read_dashboard_summary(session, context.business_id)


@router.get("/today", response_model=DashboardTodayRead)
def dashboard_today_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> DashboardTodayRead:
    return read_dashboard_today(session, context.business_id, limit=limit)


@router.get("/recent-requests", response_model=list[ServiceRequestRead])
def dashboard_recent_requests_endpoint(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[ServiceRequestRead]:
    return read_recent_requests(session, context.business_id, limit=limit)
