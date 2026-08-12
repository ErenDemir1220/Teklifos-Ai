"""FastAPI application entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from . import config
from .abuse_service import prune_expired_registration_attempts
from .config import (
    CORS_ALLOWED_ORIGINS,
    MAX_IMAGE_UPLOAD_REQUEST_BYTES,
    MAX_REQUEST_BODY_BYTES,
    validate_runtime_configuration,
)
from .database import engine, migrate_database
from .file_cleanup_service import process_file_cleanup_tasks
from .image_storage import product_image_storage_ready
from .request_limits import RequestBodyLimitMiddleware
from .routers.auth import router as auth_router
from .routers.businesses import router as businesses_router
from .routers.campaigns import router as campaigns_router
from .routers.plans import router as plans_router
from .routers.privacy import router as privacy_router
from .routers.product_images import router as product_images_router
from .routers.products import router as products_router
from .routers.public_coupons import router as public_coupons_router
from .routers.team import router as team_router
from .routers.verification import router as verification_router
from .seed import seed_plans
from .teklifos.routers.business_pool import router as business_pool_router
from .teklifos.routers.catalog import router as catalog_router
from .teklifos.routers.customer_portal import router as customer_portal_router
from .teklifos.routers.customers import router as customers_router
from .teklifos.routers.dashboard import router as dashboard_router
from .teklifos.routers.quotations import quotation_router, request_router
from .teklifos.routers.request_images import router as request_images_router
from .teklifos.routers.service_requests import router as service_requests_router
from .teklifos.routers.workflow import (
    appointment_router,
    request_workflow_router,
    work_order_router,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    validate_runtime_configuration()
    migrate_database()
    with Session(engine) as session:
        seed_plans(session)
        process_file_cleanup_tasks(session)
        prune_expired_registration_attempts(session)
    yield


app = FastAPI(
    title="TEKLİFOS AI API",
    version="0.1.0",
    description="Web ve mobil teknik servis uygulamasının kullandığı merkezi işletme API'si.",
    lifespan=lifespan,
)
app.add_middleware(
    RequestBodyLimitMiddleware,
    max_body_bytes=MAX_REQUEST_BODY_BYTES,
    image_upload_max_body_bytes=MAX_IMAGE_UPLOAD_REQUEST_BYTES,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(businesses_router)
app.include_router(campaigns_router)
app.include_router(products_router)
app.include_router(product_images_router)
app.include_router(public_coupons_router)
app.include_router(plans_router)
app.include_router(privacy_router)
app.include_router(team_router)
app.include_router(verification_router)
app.include_router(customers_router)
app.include_router(dashboard_router)
app.include_router(service_requests_router)
app.include_router(request_images_router)
app.include_router(catalog_router)
app.include_router(request_router)
app.include_router(quotation_router)
app.include_router(request_workflow_router)
app.include_router(appointment_router)
app.include_router(work_order_router)
app.include_router(customer_portal_router)
app.include_router(business_pool_router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "esnafos-backend"}


def analysis_provider_configuration_ready() -> bool:
    if config.ANALYSIS_MODE == "disabled":
        return True
    if not config.CV_SERVICE_URL or not config.CV_SERVICE_TOKEN:
        return False
    if config.ANALYSIS_MODE == "providers":
        return bool(config.ML_SERVICE_URL and config.ML_SERVICE_TOKEN)
    return config.ANALYSIS_MODE == "cv_only"


@app.get("/ready", tags=["system"])
def readiness_check() -> dict[str, object]:
    """Probe local dependencies without calling billable external providers."""

    try:
        with Session(engine) as session:
            session.exec(text("SELECT 1")).one()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Backend veritabanı bağlantısı hazır değil.",
        ) from exc
    if not product_image_storage_ready():
        raise HTTPException(
            status_code=503,
            detail="Ürün görseli depolama alanı yazma ve silme için hazır değil.",
        )
    if not analysis_provider_configuration_ready():
        raise HTTPException(
            status_code=503,
            detail="Etkin analiz sağlayıcılarının yapılandırması hazır değil.",
        )
    return {
        "status": "ready",
        "service": "esnafos-backend",
        "components": {
            "database": "ready",
            "product_image_storage": "ready",
            "analysis_provider_configuration": "ready",
        },
    }
