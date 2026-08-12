"""Service-request image versioning and explainable quality aggregation."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func
from sqlmodel import Session, select

from ..analysis_contracts import ANALYSIS_CONTRACT_VERSION
from ..analysis_service import ProductImageAnalysisResolution
from ..config import (
    TEKLIFOS_IMAGE_LIGHT_THRESHOLD,
    TEKLIFOS_IMAGE_QUALITY_THRESHOLD,
    TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD,
    TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT,
    TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH,
    TEKLIFOS_RECOMMENDED_IMAGE_HEIGHT,
    TEKLIFOS_RECOMMENDED_IMAGE_WIDTH,
)
from ..image_storage import PreparedImage
from .models import ImageAssessment, RequestImage, ServiceRequest


def current_request_image(
    session: Session,
    service_request_id: UUID,
) -> RequestImage | None:
    return session.exec(
        select(RequestImage).where(
            RequestImage.service_request_id == service_request_id,
            RequestImage.is_current.is_(True),
        )
    ).first()


def record_request_image_upload(
    session: Session,
    request: ServiceRequest,
    actor_user_id: UUID,
    image: PreparedImage,
    storage_locator: str,
) -> RequestImage:
    current = current_request_image(session, request.id)
    if current is not None:
        current.is_current = False
        session.add(current)
    latest_version = int(
        session.exec(
            select(func.coalesce(func.max(RequestImage.version_number), 0)).where(
                RequestImage.service_request_id == request.id
            )
        ).one()
        or 0
    )
    version = RequestImage(
        business_id=request.business_id,
        service_request_id=request.id,
        created_by_user_id=actor_user_id,
        version_number=latest_version + 1,
        storage_locator=storage_locator,
        original_filename=image.original_filename,
        content_type=image.content_type,
        file_size_bytes=len(image.content),
        width_pixels=image.width,
        height_pixels=image.height,
        content_sha256=image.content_sha256,
        is_current=True,
    )
    session.add(version)
    session.flush()
    return version


def resolution_score(width: int, height: int) -> float:
    minimum_area = (
        TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH * TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT
    )
    recommended_area = (
        TEKLIFOS_RECOMMENDED_IMAGE_WIDTH * TEKLIFOS_RECOMMENDED_IMAGE_HEIGHT
    )
    area = width * height
    if recommended_area <= minimum_area:
        return 100.0
    progress = (area - minimum_area) / (recommended_area - minimum_area)
    return round(max(60.0, min(100.0, 60.0 + 40.0 * progress)), 2)


def _damage_visibility_summary(
    request: ServiceRequest,
    photo_sufficient: bool | None,
) -> str:
    if photo_sufficient is None:
        return (
            "Fotoğraf değerlendirilemedi; hasar görünürlüğü için otomatik tespit "
            "yapılmadı. Manuel inceleme gerekir."
        )
    user_statement = request.damage_visible_by_user
    if user_statement is True:
        prefix = "Kullanıcı hasarın fotoğrafta görünür olduğunu belirtti."
    elif user_statement is False:
        prefix = "Kullanıcı hasarın fotoğrafta görünür olmadığını belirtti."
    else:
        prefix = "Kullanıcı hasarın görünürlüğü hakkında seçim yapmadı."
    sufficiency = (
        "Fotoğraf ön değerlendirme için teknik olarak yeterli."
        if photo_sufficient
        else "Fotoğrafın teknik kalitesi yetersiz; yeni fotoğraf önerilir."
    )
    return f"{prefix} {sufficiency} Bu sonuç otomatik hasar tespiti değildir."


def build_image_assessment(
    *,
    request: ServiceRequest,
    image: RequestImage,
    actor_user_id: UUID,
    analysis_mode: str,
    resolution: ProductImageAnalysisResolution,
) -> ImageAssessment:
    measured = resolution.image_analysis
    if measured is None:
        return ImageAssessment(
            business_id=request.business_id,
            service_request_id=request.id,
            request_image_id=image.id,
            requested_by_user_id=actor_user_id,
            analysis_mode=analysis_mode,
            status="failed",
            contract_version=ANALYSIS_CONTRACT_VERSION,
            damage_visibility_summary=_damage_visibility_summary(request, None),
            provider_latency_ms=resolution.provider_latency_ms,
            error_code=resolution.source,
            error_message=(" ".join(resolution.warnings)[:500] or None),
        )

    image_resolution_score = resolution_score(
        image.width_pixels,
        image.height_pixels,
    )
    total_score = round(
        measured.sharpness_score * 0.4
        + measured.light_score * 0.3
        + image_resolution_score * 0.3,
        2,
    )
    sufficient = (
        total_score >= TEKLIFOS_IMAGE_QUALITY_THRESHOLD
        and measured.light_score >= TEKLIFOS_IMAGE_LIGHT_THRESHOLD
        and measured.sharpness_score >= TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD
    )
    return ImageAssessment(
        business_id=request.business_id,
        service_request_id=request.id,
        request_image_id=image.id,
        requested_by_user_id=actor_user_id,
        analysis_mode=analysis_mode,
        status="completed",
        contract_version=ANALYSIS_CONTRACT_VERSION,
        algorithm_version=resolution.model_versions.get("cv"),
        light_score=round(measured.light_score, 2),
        sharpness_score=round(measured.sharpness_score, 2),
        resolution_score=image_resolution_score,
        total_quality_score=total_score,
        photo_sufficient=sufficient,
        damage_visibility_summary=_damage_visibility_summary(request, sufficient),
        provider_latency_ms=resolution.provider_latency_ms,
    )
