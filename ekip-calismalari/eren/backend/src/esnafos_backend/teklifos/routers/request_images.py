"""Secure service-request photo and CV quality endpoints."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlmodel import select
from starlette.concurrency import run_in_threadpool

from ...analysis_service import resolve_cv_image_analysis
from ...config import (
    TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT,
    TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH,
)
from ...dependencies import (
    CurrentUserDep,
    SessionDep,
    WorkspaceDep,
    require_ai_access,
    require_editor,
)
from ...file_cleanup_service import process_file_cleanup_tasks
from ...image_policy import assert_image_upload_capacity
from ...image_storage import (
    ImageUploadError,
    delete_stored_image,
    prepare_image,
    provider_request_image_url,
    store_request_image,
    stored_image_path,
)
from ...models import ActivityLog, FileCleanupTask
from ...schemas import AnalysisMode
from ...workspace_transactions import workspace_write_lock
from ..errors import TeklifosError, TeklifosRoute
from ..image_service import (
    build_image_assessment,
    current_request_image,
    record_request_image_upload,
)
from ..models import ImageAssessment, RequestImage
from ..schemas import (
    ImageAssessmentCreate,
    ImageAssessmentRead,
    RequestImageRead,
)
from ..services import read_service_request

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/service-requests/{request_id}",
    tags=["teklifos-request-images"],
    route_class=TeklifosRoute,
)


def _owned_image(
    session: SessionDep,
    business_id: UUID,
    request_id: UUID,
    image_id: UUID,
) -> RequestImage:
    image = session.exec(
        select(RequestImage).where(
            RequestImage.id == image_id,
            RequestImage.service_request_id == request_id,
            RequestImage.business_id == business_id,
        )
    ).first()
    if image is None:
        raise TeklifosError(404, "REQUEST_IMAGE_NOT_FOUND", "Talep görseli bulunamadı.")
    return image


@router.get("/images", response_model=list[RequestImageRead])
def list_request_images(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[RequestImage]:
    read_service_request(session, context.business_id, request_id)
    return list(
        session.exec(
            select(RequestImage)
            .where(
                RequestImage.service_request_id == request_id,
                RequestImage.business_id == context.business_id,
            )
            .order_by(RequestImage.version_number.desc())
        ).all()
    )


@router.post("/images", response_model=RequestImageRead)
async def upload_request_image(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    image: UploadFile = File(...),  # noqa: B008 - FastAPI framework default
) -> RequestImage:
    require_editor(context)
    read_service_request(session, context.business_id, request_id)
    try:
        prepared = await prepare_image(
            image,
            min_width=TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH,
            min_height=TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT,
        )
    except ImageUploadError as exc:
        raise TeklifosError(422, "INVALID_REQUEST_IMAGE", str(exc)) from exc
    finally:
        await image.close()

    storage_locator = ""
    committed = False
    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
            request = read_service_request(session, context.business_id, request_id)
            current = current_request_image(session, request.id)
            if current is not None and current.content_sha256 == prepared.content_sha256:
                return current

            assert_image_upload_capacity(
                session,
                business_id=context.business_id,
                subject="service_request",
                subject_id=request.id,
                incoming_bytes=len(prepared.content),
            )

            storage_locator = await run_in_threadpool(
                store_request_image,
                prepared,
                business_id=context.business_id,
                request_id=request.id,
            )
            version = record_request_image_upload(
                session,
                request,
                context.user_id,
                prepared,
                storage_locator,
            )
            session.add(
                ActivityLog(
                    business_id=context.business_id,
                    actor_user_id=context.user_id,
                    action="service_request.image_uploaded",
                    entity_type="request_image",
                    entity_id=version.id,
                    details={
                        "service_request_id": str(request.id),
                        "version_number": version.version_number,
                        "content_type": version.content_type,
                        "file_size_bytes": version.file_size_bytes,
                    },
                )
            )
            session.commit()
            committed = True
            session.refresh(version)
            return version
    finally:
        if storage_locator and not committed:
            try:
                await run_in_threadpool(delete_stored_image, storage_locator)
            except OSError as exc:
                session.rollback()
                session.add(
                    FileCleanupTask(
                        business_id=context.business_id,
                        storage_locator=storage_locator,
                        last_error=type(exc).__name__,
                    )
                )
                try:
                    session.commit()
                except Exception:  # pragma: no cover - defensive orphan logging
                    session.rollback()
                    logger.exception("Could not enqueue failed request-image cleanup")


@router.get("/images/{image_id}/content", response_class=FileResponse)
def read_request_image_content(
    request_id: UUID,
    image_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> FileResponse:
    read_service_request(session, context.business_id, request_id)
    image = _owned_image(
        session,
        context.business_id,
        request_id,
        image_id,
    )
    if image.storage_deleted_at is not None:
        raise TeklifosError(
            404,
            "REQUEST_IMAGE_CONTENT_NOT_FOUND",
            "Talep gÃ¶rseli bulunamadÄ±.",
        )
    try:
        path = stored_image_path(image.storage_locator)
    except FileNotFoundError as exc:
        raise TeklifosError(404, "REQUEST_IMAGE_CONTENT_NOT_FOUND", "Talep görseli bulunamadı.") from exc
    return FileResponse(
        path,
        media_type=image.content_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/images/current", status_code=status.HTTP_204_NO_CONTENT)
def remove_current_request_image(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> Response:
    require_editor(context)
    cleanup_task_id: UUID | None = None
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        request = read_service_request(session, context.business_id, request_id)
        image = current_request_image(session, request.id)
        if image is None:
            raise TeklifosError(404, "REQUEST_IMAGE_NOT_FOUND", "Güncel talep görseli bulunamadı.")
        image.is_current = False
        image.storage_deleted_at = datetime.now(timezone.utc)
        session.add(image)
        cleanup_task = FileCleanupTask(
            business_id=context.business_id,
            storage_locator=image.storage_locator,
        )
        session.add(cleanup_task)
        cleanup_task_id = cleanup_task.id
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="service_request.image_removed",
                entity_type="request_image",
                entity_id=image.id,
                details={"service_request_id": str(request.id)},
            )
        )
        session.commit()
    if cleanup_task_id is not None:
        process_file_cleanup_tasks(session, [cleanup_task_id])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/images/{image_id}/assessments",
    response_model=ImageAssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def assess_request_image(
    request_id: UUID,
    image_id: UUID,
    payload: ImageAssessmentCreate,
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
) -> ImageAssessment:
    require_editor(context)
    require_ai_access(context, user, session)
    request = read_service_request(session, context.business_id, request_id)
    image = _owned_image(session, context.business_id, request.id, image_id)
    if not image.is_current:
        raise TeklifosError(409, "STALE_REQUEST_IMAGE", "Yalnız güncel talep görseli değerlendirilebilir.")

    device_name = " ".join(
        part for part in (request.brand, request.model) if part
    ) or request.device_type
    resolution = resolve_cv_image_analysis(
        subject_id=str(request.id),
        name=device_name,
        category=request.fault_category,
        analysis_mode=AnalysisMode(payload.analysis_mode),
        image_url=provider_request_image_url(image),
    )

    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        locked_request = read_service_request(session, context.business_id, request_id)
        locked_image = _owned_image(
            session,
            context.business_id,
            locked_request.id,
            image_id,
        )
        if not locked_image.is_current:
            raise TeklifosError(409, "STALE_REQUEST_IMAGE", "Analiz sırasında talep görseli değişti; tekrar deneyin.")
        assessment = build_image_assessment(
            request=locked_request,
            image=locked_image,
            actor_user_id=context.user_id,
            analysis_mode=payload.analysis_mode,
            resolution=resolution,
        )
        session.add(assessment)
        session.flush()
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="service_request.image_assessed",
                entity_type="image_assessment",
                entity_id=assessment.id,
                details={
                    "service_request_id": str(locked_request.id),
                    "request_image_id": str(locked_image.id),
                    "status": assessment.status,
                    "source": resolution.source,
                },
            )
        )
        session.commit()
        session.refresh(assessment)
        return assessment


@router.get("/image-assessments", response_model=list[ImageAssessmentRead])
def list_image_assessments(
    request_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[ImageAssessment]:
    read_service_request(session, context.business_id, request_id)
    return list(
        session.exec(
            select(ImageAssessment)
            .where(
                ImageAssessment.service_request_id == request_id,
                ImageAssessment.business_id == context.business_id,
            )
            .order_by(ImageAssessment.created_at.desc())
            .limit(limit)
        ).all()
    )
