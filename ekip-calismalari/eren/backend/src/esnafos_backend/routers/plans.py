"""Public plan comparison and workspace usage counters."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import func
from sqlmodel import select

from ..campaign_publication import effective_publication_status
from ..dependencies import CurrentUserDep, SessionDep, WorkspaceDep
from ..models import (
    BusinessMembership,
    Campaign,
    PlanDefinition,
    Product,
    UsageEvent,
)
from ..schemas import AccountUsageRead, PlanRead, UsageCounter
from ..subscription_service import current_subscription

router = APIRouter(prefix="/api/v1", tags=["plans"])


@router.get("/plans", response_model=list[PlanRead])
def list_plans(session: SessionDep) -> list[PlanDefinition]:
    return list(session.exec(select(PlanDefinition).order_by(PlanDefinition.code)).all())


def _count(session: SessionDep, statement) -> int:
    return int(session.exec(statement).one() or 0)


@router.get("/account/usage", response_model=AccountUsageRead, tags=["account"])
def read_workspace_usage(
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
) -> AccountUsageRead:
    subscription = current_subscription(
        session,
        context.business_id,
        {"active", "pending_verification"},
    )
    plan = (
        session.get(PlanDefinition, subscription.plan_code)
        if subscription is not None
        else None
    )
    if plan is None:
        raise HTTPException(status_code=409, detail="Aktif işletme planı bulunamadı.")

    period_start = datetime.now(timezone.utc).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    products = _count(
        session,
        select(func.count()).select_from(Product).where(
            Product.business_id == context.business_id
        ),
    )
    team_members = _count(
        session,
        select(func.count()).select_from(BusinessMembership).where(
            BusinessMembership.business_id == context.business_id,
            BusinessMembership.is_active.is_(True),
        ),
    )
    published_campaigns = session.exec(
        select(Campaign).where(
            Campaign.business_id == context.business_id,
            Campaign.public_code.is_not(None),
        )
    ).all()
    active_qr = sum(
        effective_publication_status(campaign) in {"active", "scheduled"}
        for campaign in published_campaigns
    )

    def monthly_usage(metric: str) -> int:
        return _count(
            session,
            select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                UsageEvent.business_id == context.business_id,
                UsageEvent.metric == metric,
                UsageEvent.created_at >= period_start,
            ),
        )

    return AccountUsageRead(
        plan_code=plan.code,
        subscription_status=subscription.status,
        ai_features_enabled=(
            subscription.status == "active" and user.email_verified_at is not None
        ),
        products=UsageCounter(used=products, limit=plan.product_limit),
        campaign_recommendations=UsageCounter(
            used=monthly_usage("campaign_recommendation"),
            limit=plan.monthly_campaign_recommendation_limit,
        ),
        image_analyses=UsageCounter(
            used=monthly_usage("image_analysis"),
            limit=plan.monthly_image_analysis_limit,
        ),
        active_qr_campaigns=UsageCounter(
            used=active_qr,
            limit=plan.active_qr_campaign_limit,
        ),
        team_members=UsageCounter(
            used=team_members,
            limit=plan.team_member_limit,
        ),
    )
