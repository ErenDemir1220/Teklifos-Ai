"""Short-lived, signed image delivery for the separately deployed CV service."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from ..dependencies import SessionDep
from ..image_storage import provider_signature_is_valid, stored_image_path
from ..models import ProductImageVersion
from ..teklifos.models import RequestImage

router = APIRouter(tags=["product-images"])


@router.get(
    "/api/v1/provider-images/{image_version_id}",
    include_in_schema=False,
)
def read_provider_image(
    image_version_id: UUID,
    session: SessionDep,
    expires: int = Query(ge=1),
    signature: str = Query(min_length=64, max_length=64, pattern=r"^[0-9a-f]+$"),
) -> FileResponse:
    image_version = session.get(ProductImageVersion, image_version_id)
    if image_version is None or not provider_signature_is_valid(
        image_version,
        expires=expires,
        signature=signature,
    ):
        raise HTTPException(status_code=404, detail="Görsel erişimi bulunamadı.")
    try:
        path = stored_image_path(image_version.storage_locator)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Görsel bulunamadı.") from exc
    return FileResponse(
        path,
        media_type=image_version.content_type or "application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/api/v1/provider-request-images/{image_version_id}",
    include_in_schema=False,
)
def read_provider_request_image(
    image_version_id: UUID,
    session: SessionDep,
    expires: int = Query(ge=1),
    signature: str = Query(min_length=64, max_length=64, pattern=r"^[0-9a-f]+$"),
) -> FileResponse:
    image_version = session.get(RequestImage, image_version_id)
    if image_version is None or not provider_signature_is_valid(
        image_version,
        expires=expires,
        signature=signature,
        purpose="service_request",
    ):
        raise HTTPException(status_code=404, detail="Görsel erişimi bulunamadı.")
    try:
        path = stored_image_path(image_version.storage_locator)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Görsel bulunamadı.") from exc
    return FileResponse(
        path,
        media_type=image_version.content_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )
