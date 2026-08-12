"""Shared storage and rate limits for product and service-request images."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from .models import ActivityLog, PlanDefinition, ProductImageVersion
from .subscription_service import current_subscription
from .teklifos.models import RequestImage

ImageSubject = Literal["product", "service_request"]


def assert_image_upload_capacity(
    session: Session,
    *,
    business_id: UUID,
    subject: ImageSubject,
    subject_id: UUID,
    incoming_bytes: int,
) -> None:
    subscription = current_subscription(session, business_id, {"active"})
    plan = (
        session.get(PlanDefinition, subscription.plan_code)
        if subscription is not None
        else None
    )
    if plan is None:
        raise HTTPException(
            status_code=403,
            detail="Görsel yüklemek için aktif işletme planı gereklidir.",
        )

    product_bytes = int(
        session.exec(
            select(func.coalesce(func.sum(ProductImageVersion.file_size_bytes), 0)).where(
                ProductImageVersion.business_id == business_id,
                ProductImageVersion.source_type == "upload",
            )
        ).one()
        or 0
    )
    request_bytes = int(
        session.exec(
            select(func.coalesce(func.sum(RequestImage.file_size_bytes), 0)).where(
                RequestImage.business_id == business_id,
                RequestImage.storage_deleted_at.is_(None),
            )
        ).one()
        or 0
    )
    if product_bytes + request_bytes + incoming_bytes > plan.product_image_storage_limit_bytes:
        raise HTTPException(
            status_code=403,
            detail=(
                f"{plan.name} planının görsel depolama sınırı doldu. "
                "Eski görselleri temizleyin veya planı yükseltin."
            ),
        )

    version_model = ProductImageVersion if subject == "product" else RequestImage
    subject_column = (
        ProductImageVersion.product_id
        if subject == "product"
        else RequestImage.service_request_id
    )
    version_count = int(
        session.exec(
            select(func.count())
            .select_from(version_model)
            .where(
                subject_column == subject_id,
                version_model.business_id == business_id,
            )
        ).one()
    )
    if version_count >= plan.product_image_version_limit:
        raise HTTPException(
            status_code=403,
            detail=(
                f"{plan.name} planının kayıt başına "
                f"{plan.product_image_version_limit} görsel sürümü sınırı doldu."
            ),
        )

    recent_uploads = int(
        session.exec(
            select(func.count()).select_from(ActivityLog).where(
                ActivityLog.business_id == business_id,
                ActivityLog.action.in_(
                    {"product.image_uploaded", "service_request.image_uploaded"}
                ),
                ActivityLog.created_at >= datetime.now(timezone.utc) - timedelta(hours=1),
            )
        ).one()
    )
    if recent_uploads >= plan.hourly_product_image_upload_limit:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Saatlik {plan.hourly_product_image_upload_limit} görsel yükleme "
                "sınırı doldu. Daha sonra tekrar deneyin."
            ),
        )
