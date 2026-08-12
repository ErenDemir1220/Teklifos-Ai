"""Authenticated and workspace-scoped product CRUD endpoints."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    File,
    Header,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from starlette.concurrency import run_in_threadpool

from ..analysis_contracts import ANALYSIS_CONTRACT_VERSION
from ..analysis_lifecycle import (
    decode_persisted_image_analysis,
    ensure_current_image_version,
    ensure_image_analysis_quota_available,
    latest_cached_image_analysis,
    persist_analysis_run,
    product_analysis_would_be_charged,
)
from ..analysis_service import (
    live_product_analysis_will_run,
    resolve_product_image_analysis,
)
from ..config import APP_ENVIRONMENT, PUBLIC_API_URL
from ..dependencies import (
    CurrentUserDep,
    SessionDep,
    WorkspaceContext,
    WorkspaceDep,
    require_admin,
    require_ai_access,
    require_editor,
)
from ..file_cleanup_service import process_file_cleanup_tasks
from ..image_policy import assert_image_upload_capacity
from ..image_storage import (
    ImageUploadError,
    delete_stored_image,
    prepare_product_image,
    provider_image_url,
    store_product_image,
    stored_image_path,
)
from ..models import (
    ActivityLog,
    AnalysisRun,
    AnalysisUsageLedger,
    BusinessMembership,
    Campaign,
    FileCleanupTask,
    PlanDefinition,
    Product,
    ProductAnalysisRequest,
    ProductCreationRequest,
    ProductImageVersion,
)
from ..product_image_service import (
    current_product_image_version,
    record_product_image_upload_version,
    record_product_image_url_version,
)
from ..schemas import (
    MembershipRole,
    ProductAnalysisCreate,
    ProductAnalysisRead,
    ProductCreate,
    ProductImagePruneRead,
    ProductImageVersionRead,
    ProductRead,
    ProductUpdate,
)
from ..security import hash_durable_signal
from ..subscription_service import current_subscription
from ..workspace_transactions import workspace_write_lock

router = APIRouter(prefix="/api/v1/products", tags=["products"])
logger = logging.getLogger(__name__)
OptionalIdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
]


def _product_creation_fingerprint(payload: ProductCreate) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _product_analysis_fingerprint(
    input_snapshot: dict[str, object],
) -> str:
    canonical = json.dumps(
        input_snapshot,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _replay_product_analysis(
    stored_request: ProductAnalysisRequest,
    request_fingerprint: str,
) -> ProductAnalysisRead:
    if stored_request.request_fingerprint != request_fingerprint:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "IDEMPOTENCY_KEY_CONFLICT",
                "message": "Idempotency-Key farklı bir ürün analizi isteğinde kullanılmış.",
            },
        )
    if stored_request.status == "pending":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "IDEMPOTENCY_REQUEST_IN_PROGRESS",
                "message": (
                    "Aynı ürün analizi isteği hâlen işleniyor; "
                    "kısa süre sonra tekrarlayın."
                ),
            },
        )
    try:
        return ProductAnalysisRead.model_validate(stored_request.response_snapshot)
    except (TypeError, ValidationError) as exc:
        raise HTTPException(
            status_code=409,
            detail="Önceki ürün analizi sonucu güvenli biçimde tekrar oynatılamıyor.",
        ) from exc


def _product_creation_request(
    session: SessionDep,
    context: WorkspaceContext,
    request_key_hash: str,
) -> ProductCreationRequest | None:
    return session.exec(
        select(ProductCreationRequest).where(
            ProductCreationRequest.business_id == context.business_id,
            ProductCreationRequest.actor_user_id == context.user_id,
            ProductCreationRequest.idempotency_key_hash == request_key_hash,
        )
    ).first()


def _replay_product_creation(
    stored_request: ProductCreationRequest,
    request_fingerprint: str,
    response: Response,
) -> ProductRead:
    if stored_request.request_fingerprint != request_fingerprint:
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key farklı bir ürün isteğinde kullanılmış.",
        )
    try:
        snapshot = ProductRead.model_validate(stored_request.response_snapshot)
    except (TypeError, ValidationError) as exc:
        raise HTTPException(
            status_code=409,
            detail="Önceki ürün sonucu güvenli biçimde tekrar oynatılamıyor.",
        ) from exc
    response.status_code = status.HTTP_200_OK
    return snapshot


def _require_fresh_product_role(
    context: WorkspaceContext,
    session: SessionDep,
    allowed_roles: set[str],
) -> BusinessMembership:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == context.business_id,
            BusinessMembership.user_id == context.user_id,
            BusinessMembership.is_active.is_(True),
        )
    ).first()
    if membership is None or membership.role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Bu ürün işlemi için güncel ekip yetkiniz yeterli değil.",
        )
    return membership


def _get_owned_product(
    product_id: UUID, context: WorkspaceContext, session: SessionDep
) -> Product:
    statement = select(Product).where(
        Product.id == product_id,
        Product.business_id == context.business_id,
    )
    product = session.exec(statement).first()
    if product is None:
        raise HTTPException(status_code=404, detail="Ürün bulunamadı.")
    return product


def _assert_product_capacity(context: WorkspaceContext, session: SessionDep) -> None:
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
    count_statement = select(func.count()).select_from(Product).where(
        Product.business_id == context.business_id
    )
    product_count = session.exec(count_statement).one()
    if product_count >= plan.product_limit:
        raise HTTPException(
            status_code=403,
            detail=f"{plan.name} planının {plan.product_limit} ürün limiti doldu.",
        )


def _assert_image_upload_capacity(
    context: WorkspaceContext,
    session: SessionDep,
    product_id: UUID,
    incoming_bytes: int,
) -> None:
    assert_image_upload_capacity(
        session,
        business_id=context.business_id,
        subject="product",
        subject_id=product_id,
        incoming_bytes=incoming_bytes,
    )


def _product_analysis_input_snapshot(
    product: Product,
    image_version: ProductImageVersion,
    analysis_mode: str,
    demo_mode: bool = False,
) -> dict[str, object]:
    """Canonical CV input used both for stale checks and durable audit."""

    return {
        "contract_version": ANALYSIS_CONTRACT_VERSION,
        "analysis_mode": analysis_mode,
        "demo_mode": demo_mode,
        "product": {
            "id": str(product.id),
            "name": product.name,
            "category": product.category,
            "image_url": product.image_url,
            "image_version_id": str(image_version.id),
        },
    }


def _record_activity(
    context: WorkspaceContext,
    session: SessionDep,
    action: str,
    product_id: UUID,
) -> None:
    session.add(
        ActivityLog(
            business_id=context.business_id,
            actor_user_id=context.user_id,
            action=action,
            entity_type="product",
            entity_id=product_id,
        )
    )


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    session: SessionDep,
    context: WorkspaceDep,
    response: Response,
    idempotency_key: OptionalIdempotencyKey = None,
) -> ProductRead:
    require_editor(context)
    request_fingerprint = _product_creation_fingerprint(payload)
    request_key_hash = (
        hash_durable_signal(
            "product-creation-idempotency",
            f"{context.business_id}:{context.user_id}:{idempotency_key}",
        )
        if idempotency_key is not None
        else None
    )
    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_product_role(
                context,
                session,
                {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value},
            )
            if request_key_hash is not None:
                stored_request = _product_creation_request(
                    session, context, request_key_hash
                )
                if stored_request is not None:
                    return _replay_product_creation(
                        stored_request, request_fingerprint, response
                    )
            _assert_product_capacity(context, session)
            product = Product.model_validate(
                payload,
                update={"business_id": context.business_id},
            )
            session.add(product)
            session.flush()
            if product.image_url is not None:
                record_product_image_url_version(
                    session,
                    product,
                    context.user_id,
                )
            product_snapshot = ProductRead.model_validate(product)
            if request_key_hash is not None:
                session.add(
                    ProductCreationRequest(
                        business_id=context.business_id,
                        actor_user_id=context.user_id,
                        idempotency_key_hash=request_key_hash,
                        request_fingerprint=request_fingerprint,
                        product_id=product.id,
                        response_snapshot=product_snapshot.model_dump(mode="json"),
                    )
                )
                session.flush()
            _record_activity(context, session, "product.created", product.id)
            session.commit()
    except IntegrityError as exc:
        session.rollback()
        if request_key_hash is not None:
            stored_request = _product_creation_request(
                session, context, request_key_hash
            )
            if stored_request is not None:
                return _replay_product_creation(
                    stored_request, request_fingerprint, response
                )
        raise HTTPException(
            status_code=409,
            detail="Ürün eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc
    return product_snapshot


@router.get("", response_model=list[ProductRead])
def list_products(session: SessionDep, context: WorkspaceDep) -> list[Product]:
    statement = (
        select(Product)
        .where(Product.business_id == context.business_id)
        .order_by(Product.created_at.desc())
    )
    return list(session.exec(statement).all())


@router.get("/{product_id}", response_model=ProductRead)
def read_product(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> Product:
    return _get_owned_product(product_id, context, session)


@router.get("/{product_id}/images", response_model=list[ProductImageVersionRead])
def list_product_image_versions(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[ProductImageVersion]:
    _get_owned_product(product_id, context, session)
    return list(
        session.exec(
            select(ProductImageVersion)
            .where(
                ProductImageVersion.product_id == product_id,
                ProductImageVersion.business_id == context.business_id,
            )
            .order_by(ProductImageVersion.version_number.desc())
        ).all()
    )


@router.post(
    "/{product_id}/images/prune",
    response_model=ProductImagePruneRead,
)
def prune_product_image_versions(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> ProductImagePruneRead:
    """Remove only non-current versions that no analysis audit references."""

    require_admin(context)
    cleanup_task_ids: list[UUID] = []
    deleted_versions = 0
    scheduled_reclaim_bytes = 0
    retained_referenced_versions = 0
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_product_role(
            context,
            session,
            {MembershipRole.ADMIN.value},
        )
        product = _get_owned_product(product_id, context, session)
        versions = session.exec(
            select(ProductImageVersion).where(
                ProductImageVersion.product_id == product.id,
                ProductImageVersion.business_id == context.business_id,
                ProductImageVersion.is_current.is_(False),
            )
        ).all()
        for version in versions:
            referenced = session.exec(
                select(AnalysisRun.id).where(
                    AnalysisRun.product_image_version_id == version.id
                )
            ).first()
            if referenced is not None:
                retained_referenced_versions += 1
                continue
            if version.source_type == "upload":
                cleanup_task = FileCleanupTask(
                    business_id=context.business_id,
                    storage_locator=version.storage_locator,
                )
                session.add(cleanup_task)
                cleanup_task_ids.append(cleanup_task.id)
                scheduled_reclaim_bytes += version.file_size_bytes or 0
            session.delete(version)
            deleted_versions += 1
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="product.image_history_pruned",
                entity_type="product",
                entity_id=product.id,
                details={
                    "deleted_versions": deleted_versions,
                    "scheduled_reclaim_bytes": scheduled_reclaim_bytes,
                    "retained_referenced_versions": retained_referenced_versions,
                },
            )
        )
        session.commit()
    process_file_cleanup_tasks(session, cleanup_task_ids)
    return ProductImagePruneRead(
        deleted_versions=deleted_versions,
        scheduled_reclaim_bytes=scheduled_reclaim_bytes,
        retained_referenced_versions=retained_referenced_versions,
    )


@router.post("/{product_id}/image", response_model=ProductImageVersionRead)
async def upload_product_image(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
    image: UploadFile = File(...),  # noqa: B008 - FastAPI framework default
) -> ProductImageVersion:
    require_editor(context)
    require_ai_access(context, user, session)
    _get_owned_product(product_id, context, session)
    try:
        prepared = await prepare_product_image(image)
    except ImageUploadError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await image.close()

    storage_locator = ""
    committed = False
    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_product_role(
                context,
                session,
                {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value},
            )
            product = _get_owned_product(product_id, context, session)
            current = current_product_image_version(session, product.id)
            if (
                current is not None
                and current.source_type == "upload"
                and current.content_sha256 == prepared.content_sha256
            ):
                return current

            _assert_image_upload_capacity(
                context,
                session,
                product.id,
                len(prepared.content),
            )
            storage_locator = await run_in_threadpool(
                store_product_image,
                prepared,
                business_id=context.business_id,
                product_id=product_id,
            )

            version = record_product_image_upload_version(
                session,
                product,
                context.user_id,
                prepared,
                storage_locator,
            )
            product.image_url = (
                f"{PUBLIC_API_URL}/api/v1/products/{product.id}/image-content"
                f"?v={version.id}"
            )
            product.updated_at = datetime.now(timezone.utc)
            session.add(product)
            session.add(
                ActivityLog(
                    business_id=context.business_id,
                    actor_user_id=context.user_id,
                    action="product.image_uploaded",
                    entity_type="product_image_version",
                    entity_id=version.id,
                    details={
                        "product_id": str(product.id),
                        "version_number": version.version_number,
                        "content_type": version.content_type,
                        "file_size_bytes": version.file_size_bytes,
                    },
                )
            )
            session.commit()
            committed = True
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
                    logger.exception("Could not enqueue failed upload cleanup")


@router.get("/{product_id}/image-content", response_class=FileResponse)
def read_product_image_content(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    v: Annotated[UUID | None, Query()] = None,
) -> FileResponse:
    product = _get_owned_product(product_id, context, session)
    version = (
        session.exec(
            select(ProductImageVersion).where(
                ProductImageVersion.id == v,
                ProductImageVersion.product_id == product.id,
                ProductImageVersion.business_id == context.business_id,
            )
        ).first()
        if v is not None
        else current_product_image_version(session, product.id)
    )
    if version is None or version.source_type != "upload":
        raise HTTPException(status_code=404, detail="Yüklenmiş ürün görseli bulunamadı.")
    try:
        path = stored_image_path(version.storage_locator)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Ürün görseli bulunamadı.") from exc
    return FileResponse(
        path,
        media_type=version.content_type or "application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{product_id}/analyses", response_model=list[ProductAnalysisRead])
def list_product_analyses(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[ProductAnalysisRead]:
    """Return persistent product-triggered analysis history for this workspace."""

    _get_owned_product(product_id, context, session)
    rows = session.exec(
        select(AnalysisRun, AnalysisUsageLedger, ProductImageVersion)
        .join(
            AnalysisUsageLedger,
            AnalysisUsageLedger.analysis_run_id == AnalysisRun.id,
        )
        .join(
            ProductImageVersion,
            ProductImageVersion.id == AnalysisRun.product_image_version_id,
        )
        .where(
            AnalysisRun.business_id == context.business_id,
            AnalysisRun.product_id == product_id,
            AnalysisRun.trigger_source == "product",
        )
        .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    results: list[ProductAnalysisRead] = []
    for run, ledger, image_version in rows:
        image_analysis, decode_error = decode_persisted_image_analysis(run)
        warnings = list(run.warnings)
        source = str(run.analysis_sources.get("image_analysis", "unknown"))
        if decode_error is not None:
            source = decode_error
            warnings.append(
                "Bu geçmiş sonuç artık desteklenmeyen bir analiz sözleşmesine ait."
                if decode_error == "unsupported_contract"
                else "Bu geçmiş sonucun kayıtlı analiz verisi doğrulanamadı."
            )
        results.append(ProductAnalysisRead(
            analysis_run_id=run.id,
            product_id=run.product_id,
            image_version_id=image_version.id,
            image_version_number=image_version.version_number,
            image_change_number=image_version.change_number,
            image_is_current=image_version.is_current,
            analysis_mode=run.analysis_mode,
            status=run.status,
            source=source,
            image_analysis=image_analysis,
            warnings=warnings,
            charged_quantity=ledger.charged_quantity,
            credit_due=image_version.credit_due,
            created_at=run.created_at,
        ))
    return results


@router.post("/{product_id}/analysis", response_model=ProductAnalysisRead)
def analyze_product_image(
    product_id: UUID,
    payload: ProductAnalysisCreate,
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
    idempotency_key: OptionalIdempotencyKey = None,
) -> ProductAnalysisRead:
    """Analyze the current immutable image version and audit every outcome."""

    require_editor(context)
    require_ai_access(context, user, session)
    if payload.demo_mode and APP_ENVIRONMENT == "production":
        raise HTTPException(
            status_code=422,
            detail="Ön izleme analiz verisi production ortamında kullanılamaz.",
        )
    request_key_hash = (
        hash_durable_signal(
            "product-analysis-idempotency",
            f"{context.business_id}:{context.user_id}:{product_id}:{idempotency_key}",
        )
        if idempotency_key is not None
        else None
    )
    analysis_request_id: UUID | None = None
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_product_role(
            context,
            session,
            {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value},
        )
        product = _get_owned_product(product_id, context, session)
        image_version = ensure_current_image_version(
            session, product, context.user_id
        )
        if image_version is None or product.image_url is None:
            raise HTTPException(
                status_code=422,
                detail="Analiz için ürüne güncel bir görsel eklenmelidir.",
            )
        input_snapshot = _product_analysis_input_snapshot(
            product,
            image_version,
            payload.analysis_mode.value,
            payload.demo_mode,
        )
        request_fingerprint = _product_analysis_fingerprint(input_snapshot)
        if request_key_hash is not None:
            stored_request = session.exec(
                select(ProductAnalysisRequest).where(
                    ProductAnalysisRequest.business_id == context.business_id,
                    ProductAnalysisRequest.actor_user_id == context.user_id,
                    ProductAnalysisRequest.product_id == product.id,
                    ProductAnalysisRequest.idempotency_key_hash == request_key_hash,
                )
            ).first()
            if stored_request is not None:
                pending_updated_at = stored_request.updated_at
                if pending_updated_at.tzinfo is None:
                    pending_updated_at = pending_updated_at.replace(tzinfo=timezone.utc)
                if (
                    stored_request.status == "pending"
                    and pending_updated_at
                    < datetime.now(timezone.utc) - timedelta(minutes=5)
                ):
                    session.delete(stored_request)
                    session.flush()
                else:
                    return _replay_product_analysis(
                        stored_request,
                        request_fingerprint,
                    )
            analysis_request = ProductAnalysisRequest(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                product_id=product.id,
                idempotency_key_hash=request_key_hash,
                request_fingerprint=request_fingerprint,
            )
            session.add(analysis_request)
            session.flush()
            analysis_request_id = analysis_request.id
        analysis_image_url = (
            provider_image_url(image_version)
            if image_version.source_type == "upload"
            else None
        )
        charge_expected = (
            not payload.demo_mode
            and live_product_analysis_will_run(product, analysis_image_url)
            and product_analysis_would_be_charged(session, image_version)
        )
        if charge_expected:
            ensure_image_analysis_quota_available(
                session, context.business_id
            )
        snapshot_image_version_id = image_version.id
        detached_product = Product.model_validate(product)
        session.commit()

    resolution = resolve_product_image_analysis(
        detached_product,
        payload.analysis_mode,
        analysis_image_url,
        payload.demo_mode,
    )

    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_product_role(
            context,
            session,
            {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value},
        )
        product = _get_owned_product(product_id, context, session)
        image_version = ensure_current_image_version(
            session, product, context.user_id
        )
        current_snapshot = (
            _product_analysis_input_snapshot(
                product,
                image_version,
                payload.analysis_mode.value,
                payload.demo_mode,
            )
            if image_version is not None
            else None
        )
        if current_snapshot != input_snapshot:
            original_image_version = session.get(
                ProductImageVersion,
                snapshot_image_version_id,
            )
            if original_image_version is not None:
                persist_analysis_run(
                    session,
                    business_id=context.business_id,
                    product=product,
                    image_version=original_image_version,
                    actor_user_id=context.user_id,
                    trigger_source="product",
                    analysis_mode=payload.analysis_mode.value,
                    input_snapshot=input_snapshot,
                    image_analysis=None,
                    ml_prediction=None,
                    sources={
                        "image_analysis": "stale_input_discarded",
                        "provider_image_analysis": resolution.source,
                    },
                    model_versions=resolution.model_versions,
                    warnings=[
                        *resolution.warnings,
                        "Provider sonucu, analiz girdisi değiştiği için kullanılmadı.",
                    ],
                    provider_latency_ms=resolution.provider_latency_ms,
                    charge=False,
                )
                if analysis_request_id is not None:
                    analysis_request = session.get(
                        ProductAnalysisRequest, analysis_request_id
                    )
                    if analysis_request is not None:
                        session.delete(analysis_request)
                session.commit()
            raise HTTPException(
                status_code=409,
                detail=(
                    "Ürün görseli analiz sırasında değişti; güncel görselle "
                    "yeniden deneyin."
                ),
            )

        image_analysis = resolution.image_analysis
        source = resolution.source
        warnings = list(resolution.warnings)
        cache_source_run_id: UUID | None = None
        if image_analysis is None and source == "provider_failed":
            cached = latest_cached_image_analysis(
                session,
                business_id=context.business_id,
                product_id=product.id,
                image_version_id=image_version.id,
                requested_analysis_mode=payload.analysis_mode.value,
            )
            if cached is not None:
                image_analysis = cached.image_analysis
                source = "cached"
                model_versions = cached.model_versions
                cache_source_run_id = cached.source_run_id
                warnings.append(
                    "Servis kesintisi nedeniyle aynı görsel sürümünün son "
                    "başarılı sonucu kullanıldı."
                )
            else:
                model_versions = resolution.model_versions
        else:
            model_versions = resolution.model_versions

        charge = (
            source == "provider"
            and image_analysis is not None
            and product_analysis_would_be_charged(session, image_version)
        )
        if charge:
            ensure_image_analysis_quota_available(session, context.business_id)
        run, ledger = persist_analysis_run(
            session,
            business_id=context.business_id,
            product=product,
            image_version=image_version,
            actor_user_id=context.user_id,
            trigger_source="product",
            analysis_mode=payload.analysis_mode.value,
            input_snapshot=input_snapshot,
            image_analysis=image_analysis,
            ml_prediction=None,
            sources={"image_analysis": source},
            model_versions=model_versions,
            warnings=warnings,
            provider_latency_ms=resolution.provider_latency_ms,
            charge=charge,
            cache_source_run_id=cache_source_run_id,
        )
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="product.image_analyzed",
                entity_type="analysis_run",
                entity_id=run.id,
                details={
                    "product_id": str(product.id),
                    "image_version_id": str(image_version.id),
                    "analysis_mode": payload.analysis_mode.value,
                    "source": source,
                    "charged_quantity": ledger.charged_quantity,
                },
            )
        )
        result = ProductAnalysisRead(
            analysis_run_id=run.id,
            product_id=product.id,
            image_version_id=image_version.id,
            image_version_number=image_version.version_number,
            image_change_number=image_version.change_number,
            image_is_current=image_version.is_current,
            analysis_mode=payload.analysis_mode,
            status=run.status,
            source=source,
            image_analysis=image_analysis,
            warnings=warnings,
            charged_quantity=ledger.charged_quantity,
            credit_due=image_version.credit_due,
            created_at=run.created_at,
        )
        if analysis_request_id is not None:
            analysis_request = session.get(ProductAnalysisRequest, analysis_request_id)
            if analysis_request is None:
                raise HTTPException(
                    status_code=409,
                    detail="Ürün analizi tekrar kaydı bulunamadı.",
                )
            analysis_request.status = "completed"
            analysis_request.analysis_run_id = run.id
            analysis_request.response_snapshot = result.model_dump(mode="json")
            analysis_request.updated_at = datetime.now(timezone.utc)
            session.add(analysis_request)
        session.commit()
        session.refresh(run)
        return result


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> Product:
    require_editor(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_product_role(
            context,
            session,
            {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value},
        )
        product = _get_owned_product(product_id, context, session)
        previous_image_url = product.image_url
        product.sqlmodel_update(payload.model_dump(exclude_unset=True))
        if (
            "image_url" in payload.model_fields_set
            and product.image_url != previous_image_url
        ):
            record_product_image_url_version(
                session,
                product,
                context.user_id,
            )
        product.updated_at = datetime.now(timezone.utc)
        session.add(product)
        _record_activity(context, session, "product.updated", product.id)
        session.commit()
    session.refresh(product)
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> Response:
    require_admin(context)
    cleanup_task_ids: list[UUID] = []
    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_product_role(
                context, session, {MembershipRole.ADMIN.value}
            )
            product = _get_owned_product(product_id, context, session)
            upload_locators = [
                item.storage_locator
                for item in session.exec(
                    select(ProductImageVersion).where(
                        ProductImageVersion.product_id == product.id,
                        ProductImageVersion.business_id == context.business_id,
                        ProductImageVersion.source_type == "upload",
                    )
                ).all()
            ]
            campaign_exists = session.exec(
                select(Campaign.id).where(
                    Campaign.product_id == product.id,
                    Campaign.business_id == context.business_id,
                )
            ).first()
            if campaign_exists is not None:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Kampanya geçmişiyle ilişkili ürünler veri bütünlüğünü "
                        "korumak için silinemez."
                    ),
                )
            _record_activity(context, session, "product.deleted", product.id)
            for locator in upload_locators:
                cleanup_task = FileCleanupTask(
                    business_id=context.business_id,
                    storage_locator=locator,
                )
                session.add(cleanup_task)
                cleanup_task_ids.append(cleanup_task.id)
            session.delete(product)
            session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Kampanyalarda kullanılan ürün silinemez.",
        ) from exc
    process_file_cleanup_tasks(session, cleanup_task_ids)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
