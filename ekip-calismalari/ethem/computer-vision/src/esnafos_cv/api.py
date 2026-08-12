"""FastAPI boundary for the EsnafOS CV provider contract."""

from __future__ import annotations

from collections.abc import Callable
from hmac import compare_digest
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from PIL import Image

from .analysis import analyze_image
from .config import Settings
from .image_fetcher import ImageFetchError, load_image
from .schemas import AnalysisRequest, AnalysisResponse, HealthResponse

ImageLoader = Callable[[str, Settings], Image.Image]


def create_app(
    settings: Settings | None = None,
    image_loader: ImageLoader = load_image,
) -> FastAPI:
    service_settings = settings or Settings.from_env()
    application = FastAPI(
        title="EsnafOS CV",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    analysis_slots = BoundedSemaphore(
        max(1, service_settings.max_concurrent_analyses)
    )
    application.state.analysis_slots = analysis_slots

    def authorize(
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        if not service_settings.is_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Görüntü işleme servisi henüz yapılandırılmadı.",
            )
        scheme, separator, credentials = (authorization or "").partition(" ")
        if (
            not separator
            or scheme.lower() != "bearer"
            or not compare_digest(credentials, service_settings.bearer_token)
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Geçerli Bearer token zorunludur.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok" if service_settings.is_ready else "configuration_required"
        )

    @application.post(
        "/analyze",
        response_model=AnalysisResponse,
        dependencies=[Depends(authorize)],
    )
    def analyze(payload: AnalysisRequest) -> AnalysisResponse:
        if not analysis_slots.acquire(blocking=False):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Görüntü işleme servisi şu anda yoğun.",
                headers={"Retry-After": "1"},
            )
        try:
            try:
                image = image_loader(
                    str(payload.product.image_url),
                    service_settings,
                )
            except ImageFetchError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(exc),
                ) from exc
            try:
                return analyze_image(
                    image,
                    payload.analysis_mode,
                    payload.requested_features,
                )
            finally:
                image.close()
        finally:
            analysis_slots.release()

    return application


app = create_app()
