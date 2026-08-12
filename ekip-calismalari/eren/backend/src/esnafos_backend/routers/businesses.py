"""Workspace-wide business settings."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ..dependencies import SessionDep, WorkspaceContext, WorkspaceDep, require_admin
from ..models import ActivityLog, Business, BusinessMembership
from ..schemas import (
    BusinessSettingsRead,
    BusinessSettingsUpdate,
    MembershipRole,
)
from ..workspace_transactions import workspace_write_lock

router = APIRouter(prefix="/api/v1/business", tags=["business"])


def _settings_read(business: Business) -> BusinessSettingsRead:
    return BusinessSettingsRead(
        business_id=business.id,
        default_profit_target_percentage=business.default_profit_target_percentage,
        max_automatic_discount_percentage=business.max_automatic_discount_percentage,
    )


def _require_fresh_admin(
    context: WorkspaceContext,
    session: SessionDep,
) -> None:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == context.business_id,
            BusinessMembership.user_id == context.user_id,
            BusinessMembership.is_active.is_(True),
            BusinessMembership.role == MembershipRole.ADMIN.value,
        )
    ).first()
    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="İşletme ayarlarını yalnızca yönetici değiştirebilir.",
        )


@router.get("/settings", response_model=BusinessSettingsRead)
def read_business_settings(
    session: SessionDep,
    context: WorkspaceDep,
) -> BusinessSettingsRead:
    business = session.get(Business, context.business_id)
    if business is None:
        raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
    return _settings_read(business)


@router.patch("/settings", response_model=BusinessSettingsRead)
def update_business_settings(
    payload: BusinessSettingsUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> BusinessSettingsRead:
    require_admin(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_admin(context, session)
        changes = payload.model_dump(exclude_unset=True)
        business.sqlmodel_update(changes)
        business.updated_at = datetime.now(timezone.utc)
        session.add(business)
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="business.settings_updated",
                entity_type="business",
                entity_id=business.id,
                details={key: str(value) for key, value in changes.items()},
            )
        )
        session.commit()
        session.refresh(business)
    return _settings_read(business)
