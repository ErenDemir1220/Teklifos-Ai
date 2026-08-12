"""Authenticated campaign recommendation endpoint."""

from __future__ import annotations

import json
import secrets
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from eren_optimization import CampaignInputError, generate_campaign_recommendation
from fastapi import APIRouter, Header, HTTPException, Query
from sqlalchemy import func
from sqlmodel import select

from ..analysis_lifecycle import (
    campaign_analysis_would_be_charged,
    ensure_current_image_version,
    latest_cached_image_analysis,
    persist_analysis_run,
)
from ..analysis_service import (
    CampaignAnalysisResolution,
    live_analysis_will_run,
    resolve_campaign_analyses,
)
from ..campaign_publication import (
    effective_publication_status,
    performance_read,
    publication_read,
)
from ..config import APP_ENVIRONMENT
from ..dependencies import (
    CurrentUserDep,
    SessionDep,
    WorkspaceContext,
    WorkspaceDep,
    require_ai_access,
    require_editor,
)
from ..image_storage import provider_image_url
from ..models import (
    ActivityLog,
    Business,
    BusinessMembership,
    Campaign,
    CampaignAnalysisLink,
    CampaignRedemptionRequest,
    PlanDefinition,
    Product,
    ProductImageVersion,
    UsageEvent,
)
from ..product_image_service import current_product_image_version
from ..schemas import (
    CampaignOverrideCreate,
    CampaignPerformanceRead,
    CampaignPerformanceUpdate,
    CampaignPublicationRead,
    CampaignRead,
    CampaignRecommendationCreate,
    CampaignRecommendationRead,
    CampaignRecommendationSelection,
    CampaignSelectionType,
    CouponRedemptionChange,
    MembershipRole,
    RedemptionAction,
)
from ..security import hash_durable_signal
from ..subscription_service import current_subscription
from ..workspace_transactions import workspace_write_lock

router = APIRouter(prefix="/api/v1/campaigns", tags=["campaigns"])
IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
]
OptionalIdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
]


def _recommendation_fingerprint(
    payload: CampaignRecommendationCreate,
    product: Product,
    business: Business,
    image_version: ProductImageVersion | None,
) -> str:
    normalized_payload = payload.model_dump(mode="json")
    if payload.demo_mode:
        prediction = normalized_payload.get("ml_prediction")
        if isinstance(prediction, dict):
            candidates = prediction.get("campaign_candidates")
            if isinstance(candidates, list):
                for candidate in candidates:
                    if isinstance(candidate, dict):
                        for field in ("campaign_start", "campaign_end", "share_time"):
                            if field in candidate:
                                candidate[field] = "<demo-timestamp>"
    canonical = json.dumps(
        {
            "request": normalized_payload,
            "product_snapshot": {
                "id": str(product.id),
                "name": product.name,
                "category": product.category,
                "price": str(product.price),
                "cost": str(product.cost),
                "stock": product.stock,
                "profit_target_percentage": (
                    str(product.profit_target_percentage)
                    if product.profit_target_percentage is not None
                    else None
                ),
                "max_automatic_discount_percentage": (
                    str(product.max_automatic_discount_percentage)
                    if product.max_automatic_discount_percentage is not None
                    else None
                ),
                "image_url": product.image_url,
            },
            "business_snapshot": {
                "default_profit_target_percentage": str(
                    business.default_profit_target_percentage
                ),
                "max_automatic_discount_percentage": str(
                    business.max_automatic_discount_percentage
                ),
            },
            "image_version": (
                {
                    "id": str(image_version.id),
                    "version_number": image_version.version_number,
                    "content_sha256": image_version.content_sha256,
                }
                if image_version is not None
                else None
            ),
        },
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _existing_recommendation_replay(
    session: SessionDep,
    *,
    business_id: UUID,
    request_key_hash: str | None,
    request_fingerprint: str,
) -> dict | None:
    if request_key_hash is None:
        return None
    existing_campaign = session.exec(
        select(Campaign).where(
            Campaign.business_id == business_id,
            Campaign.recommendation_request_key_hash == request_key_hash,
        )
    ).first()
    if existing_campaign is None:
        return None
    if (
        existing_campaign.decision_details.get(
            "_recommendation_request_fingerprint"
        )
        != request_fingerprint
    ):
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key farklı bir kampanya isteğinde kullanılmış.",
        )
    initial_result = existing_campaign.decision_details.get(
        "_initial_recommendation_result"
    )
    if not isinstance(initial_result, dict):
        raise HTTPException(
            status_code=409,
            detail="Önceki kampanya sonucu güvenli biçimde tekrar oynatılamıyor.",
        )
    replay = deepcopy(initial_result)
    replay["campaign_id"] = str(existing_campaign.id)
    return replay


def _require_fresh_campaign_role(
    context: WorkspaceContext, session: SessionDep
) -> None:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == context.business_id,
            BusinessMembership.user_id == context.user_id,
            BusinessMembership.is_active.is_(True),
        )
    ).first()
    if membership is None or membership.role not in {
        MembershipRole.ADMIN.value,
        MembershipRole.EDITOR.value,
    }:
        raise HTTPException(
            status_code=403,
            detail="Kampanya önerisi oluşturmak için düzenleme yetkisi gerekli.",
        )


def _active_plan(
    context: WorkspaceContext,
    session: SessionDep,
    *,
    allow_pending_verification: bool = False,
) -> PlanDefinition:
    allowed_statuses = (
        {"active", "pending_verification"}
        if allow_pending_verification
        else {"active"}
    )
    subscription = current_subscription(
        session, context.business_id, allowed_statuses
    )
    plan = (
        session.get(PlanDefinition, subscription.plan_code)
        if subscription is not None
        else None
    )
    if plan is None:
        raise HTTPException(status_code=409, detail="Aktif işletme planı bulunamadı.")
    return plan


def _campaign_usage_quotas(
    plan: PlanDefinition,
    *,
    include_image_analysis: bool,
) -> list[tuple[str, int, str]]:
    quotas = [
        (
            "campaign_recommendation",
            plan.monthly_campaign_recommendation_limit,
            "kampanya önerisi",
        )
    ]
    if include_image_analysis:
        quotas.append(
            (
                "image_analysis",
                plan.monthly_image_analysis_limit,
                "görsel analiz",
            )
        )
    return quotas


def _ensure_campaign_usage_available(
    context: WorkspaceContext,
    session: SessionDep,
    *,
    include_image_analysis: bool,
) -> list[tuple[str, int, str]]:
    plan = _active_plan(context, session)
    period_start = datetime.now(timezone.utc).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    quotas = _campaign_usage_quotas(
        plan,
        include_image_analysis=include_image_analysis,
    )

    for metric, limit, label in quotas:
        if metric == "campaign_recommendation":
            used = int(
                session.exec(
                    select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                        UsageEvent.business_id == context.business_id,
                        UsageEvent.metric == metric,
                        UsageEvent.created_at >= period_start,
                    )
                ).one()
                or 0
            )
            used += int(
                session.exec(
                    select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                        UsageEvent.business_id == context.business_id,
                        UsageEvent.metric == "campaign_recommendation_reservation",
                        UsageEvent.created_at
                        >= datetime.now(timezone.utc) - timedelta(minutes=30),
                    )
                ).one()
                or 0
            )
        else:
            used = int(
                session.exec(
                    select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                        UsageEvent.business_id == context.business_id,
                        UsageEvent.metric == metric,
                        UsageEvent.created_at >= period_start,
                    )
                ).one()
                or 0
            )
        if used >= limit:
            raise HTTPException(
                status_code=403,
                detail=f"{plan.name} planının aylık {limit} {label} limiti doldu.",
            )
    return quotas


def _reserve_campaign_provider_slot(
    context: WorkspaceContext,
    session: SessionDep,
    *,
    include_image_analysis: bool,
) -> UUID:
    _ensure_campaign_usage_available(
        context,
        session,
        include_image_analysis=include_image_analysis,
    )
    reservation = UsageEvent(
        business_id=context.business_id,
        actor_user_id=context.user_id,
        metric="campaign_recommendation_reservation",
        quantity=1,
    )
    session.add(reservation)
    session.flush()
    return reservation.id


def _release_campaign_provider_slot(
    session: SessionDep,
    reservation_id: UUID,
) -> None:
    reservation = session.get(UsageEvent, reservation_id)
    if reservation is not None:
        session.delete(reservation)


def _finalize_campaign_provider_slot(
    session: SessionDep,
    reservation_id: UUID,
) -> None:
    reservation = session.get(UsageEvent, reservation_id)
    if reservation is not None:
        reservation.metric = "campaign_recommendation"
        session.add(reservation)


def _reserve_campaign_usage(
    context: WorkspaceContext,
    session: SessionDep,
    *,
    include_image_analysis: bool,
) -> None:
    quotas = _ensure_campaign_usage_available(
        context,
        session,
        include_image_analysis=include_image_analysis,
    )

    for metric, _, _ in quotas:
        # AnalysisUsageLedger owns the shared image quota event so every
        # charge has a durable reason and analysis_run reference.
        if metric == "image_analysis":
            continue
        session.add(
            UsageEvent(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                metric=metric,
                quantity=1,
            )
        )


def _engine_payload(
    request: CampaignRecommendationCreate,
    product: Product,
    default_profit_target: Decimal,
    default_max_discount: Decimal,
    analyses: CampaignAnalysisResolution,
) -> dict:
    product_profit_target = (
        request.profit_target_percentage
        if request.profit_target_percentage is not None
        else product.profit_target_percentage
    )
    product_max_discount = (
        request.max_automatic_discount_percentage
        if request.max_automatic_discount_percentage is not None
        else product.max_automatic_discount_percentage
    )
    manual_discount = None
    if request.manual_discount is not None:
        manual_discount = {
            "discount_type": request.manual_discount.discount_type.value,
            "value": float(request.manual_discount.value),
        }
    return {
        "product": {
            "name": product.name,
            "category": product.category,
            "price": float(product.price),
            "cost": float(product.cost),
            "stock": product.stock,
        },
        "business_settings": {
            "default_profit_target_percentage": float(default_profit_target),
            "max_automatic_discount_percentage": float(default_max_discount),
        },
        "campaign_request": {
            "product_profit_target_percentage": (
                float(product_profit_target)
                if product_profit_target is not None
                else None
            ),
            "product_max_automatic_discount_percentage": (
                float(product_max_discount)
                if product_max_discount is not None
                else None
            ),
            "goals": [
                {"goal": item.goal.value, "priority": item.priority}
                for item in request.goals
            ],
            "manual_discount": manual_discount,
        },
        "image_analysis": (
            analyses.image_analysis.model_dump(mode="json")
            if analyses.image_analysis is not None
            else None
        ),
        "ml_prediction": (
            analyses.ml_prediction.model_dump(mode="json")
            if analyses.ml_prediction is not None
            else None
        ),
    }


def _analysis_input_snapshot(product: Product, business: Business) -> tuple:
    """Fields whose change would make an already-fetched analysis stale."""

    return (
        product.id,
        product.name,
        product.category,
        product.price,
        product.cost,
        product.stock,
        product.profit_target_percentage,
        product.max_automatic_discount_percentage,
        product.image_url,
        business.default_profit_target_percentage,
        business.max_automatic_discount_percentage,
    )


def _analysis_run_input_snapshot(
    product: Product,
    payload: CampaignRecommendationCreate,
) -> dict:
    return {
        "product": {
            "id": str(product.id),
            "name": product.name,
            "category": product.category,
            "price": float(product.price),
            "cost": float(product.cost),
            "stock": product.stock,
            "image_url": product.image_url,
        },
        "campaign_request": payload.model_dump(mode="json"),
    }


def _attach_analysis_metadata(
    result: dict,
    analyses: CampaignAnalysisResolution,
) -> None:
    result["analysis_sources"] = dict(analyses.sources)
    warnings = list(result.get("warnings") or [])
    warnings.extend(analyses.warnings)
    result["warnings"] = list(dict.fromkeys(warnings))


def _main_recommendation_metrics(
    engine_input: dict,
    result: dict,
    *,
    is_system_final: bool,
) -> dict[str, float | None]:
    """Return metrics for the system's primary option, not a manual override."""

    if is_system_final:
        return {
            "decision_score": result.get("decision_score"),
            "estimated_additional_revenue": result.get(
                "estimated_additional_revenue"
            ),
        }

    system_only_input = deepcopy(engine_input)
    system_only_input["campaign_request"]["manual_discount"] = None
    system_only_result = generate_campaign_recommendation(
        system_only_input
    ).to_dict()
    return {
        "decision_score": system_only_result.get("decision_score"),
        "estimated_additional_revenue": system_only_result.get(
            "estimated_additional_revenue"
        ),
    }


@router.post(
    "/recommend",
    response_model=CampaignRecommendationRead,
    response_model_exclude_unset=True,
)
def recommend_campaign(
    payload: CampaignRecommendationCreate,
    session: SessionDep,
    context: WorkspaceDep,
    user: CurrentUserDep,
    idempotency_key: OptionalIdempotencyKey = None,
) -> dict:
    """Create one main recommendation and up to two alternatives."""

    if payload.demo_mode and APP_ENVIRONMENT == "production":
        raise HTTPException(
            status_code=422,
            detail="Demo analiz girdileri production ortamında kullanılamaz.",
        )
    require_editor(context)
    require_ai_access(context, user, session)
    request_key_hash = (
        hash_durable_signal(
            "campaign-recommendation-idempotency",
            f"{context.business_id}:{context.user_id}:{idempotency_key}",
        )
        if idempotency_key is not None
        else None
    )

    business_snapshot = session.get(Business, context.business_id)
    if business_snapshot is None:
        raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
    _require_fresh_campaign_role(context, session)
    product_snapshot = session.exec(
        select(Product).where(
            Product.id == payload.product_id,
            Product.business_id == context.business_id,
        )
    ).first()
    if product_snapshot is None:
        raise HTTPException(status_code=404, detail="Ürün bulunamadı.")
    snapshot_image_version = current_product_image_version(
        session, product_snapshot.id
    )
    snapshot_image_version_id = (
        snapshot_image_version.id if snapshot_image_version is not None else None
    )
    analysis_image_url = (
        provider_image_url(snapshot_image_version)
        if snapshot_image_version is not None
        and snapshot_image_version.source_type == "upload"
        else None
    )
    request_fingerprint = _recommendation_fingerprint(
        payload,
        product_snapshot,
        business_snapshot,
        snapshot_image_version,
    )
    replay = _existing_recommendation_replay(
        session,
        business_id=context.business_id,
        request_key_hash=request_key_hash,
        request_fingerprint=request_fingerprint,
    )
    if replay is not None:
        return replay

    provider_call_expected = live_analysis_will_run(
        payload,
        product_snapshot,
        analysis_image_url,
    )
    campaign_charge_expected = (
        provider_call_expected and campaign_analysis_would_be_charged()
    )
    provider_reservation_id: UUID | None = None
    if provider_call_expected:
        # Reserve a campaign slot before paid provider I/O. The reservation is
        # finalized only for a usable campaign and expires from quota checks
        # after 30 minutes if the process crashes mid-request.
        with workspace_write_lock(session, context.business_id) as locked_business:
            if locked_business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_campaign_role(context, session)
            replay = _existing_recommendation_replay(
                session,
                business_id=context.business_id,
                request_key_hash=request_key_hash,
                request_fingerprint=request_fingerprint,
            )
            if replay is not None:
                return replay
            provider_reservation_id = _reserve_campaign_provider_slot(
                context,
                session,
                include_image_analysis=campaign_charge_expected,
            )
            session.commit()
    snapshot = _analysis_input_snapshot(product_snapshot, business_snapshot)
    analysis_input_snapshot = _analysis_run_input_snapshot(product_snapshot, payload)
    # Detach the already-loaded snapshot and close the read transaction before
    # provider I/O so a slow external service cannot hold database resources.
    session.expunge(product_snapshot)
    session.expunge(business_snapshot)
    session.rollback()
    try:
        analyses = resolve_campaign_analyses(
            payload,
            product_snapshot,
            business_snapshot,
            analysis_image_url,
        )
    except Exception:
        if provider_reservation_id is not None:
            with workspace_write_lock(session, context.business_id):
                _release_campaign_provider_slot(session, provider_reservation_id)
                session.commit()
        raise

    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_campaign_role(context, session)
        product = session.exec(
            select(Product).where(
                Product.id == payload.product_id,
                Product.business_id == context.business_id,
            )
        ).first()
        if product is None:
            raise HTTPException(status_code=404, detail="Ürün bulunamadı.")
        if _analysis_input_snapshot(product, business) != snapshot:
            if provider_call_expected:
                original_image_version = (
                    session.get(ProductImageVersion, snapshot_image_version_id)
                    if snapshot_image_version_id is not None
                    else None
                )
                persist_analysis_run(
                    session,
                    business_id=context.business_id,
                    product=product,
                    image_version=original_image_version,
                    actor_user_id=context.user_id,
                    trigger_source="campaign",
                    analysis_mode=payload.analysis_mode.value,
                    input_snapshot=analysis_input_snapshot,
                    image_analysis=None,
                    ml_prediction=None,
                    sources={
                        **analyses.sources,
                        "outcome": "stale_input_discarded",
                    },
                    model_versions=analyses.model_versions,
                    warnings=[
                        *analyses.warnings,
                        "Provider sonucu, analiz girdisi değiştiği için kullanılmadı.",
                    ],
                    provider_latency_ms=analyses.provider_latency_ms,
                    charge=False,
                )
                if provider_reservation_id is not None:
                    _release_campaign_provider_slot(
                        session, provider_reservation_id
                    )
                session.commit()
            raise HTTPException(
                status_code=409,
                detail=(
                    "Ürün veya işletme ayarları analiz sırasında değişti; "
                    "kampanya isteğini güncel bilgilerle tekrarlayın."
                ),
            )

        image_version = ensure_current_image_version(
            session, product, context.user_id
        )
        cache_source_run_id: UUID | None = None
        if (
            analyses.image_analysis is None
            and analyses.sources.get("image_analysis") == "provider_failed"
            and image_version is not None
        ):
            cached = latest_cached_image_analysis(
                session,
                business_id=context.business_id,
                product_id=product.id,
                image_version_id=image_version.id,
                requested_analysis_mode=payload.analysis_mode.value,
            )
            if cached is not None:
                cache_source_run_id = cached.source_run_id
                analyses = replace(
                    analyses,
                    image_analysis=cached.image_analysis,
                    sources={
                        **analyses.sources,
                        "image_analysis": "cached",
                    },
                    model_versions=cached.model_versions,
                    warnings=(
                        *analyses.warnings,
                        (
                            "Servis kesintisi nedeniyle aynı görsel sürümünün son "
                            "başarılı görüntü analizi kullanıldı."
                        ),
                    ),
                )

        replay = _existing_recommendation_replay(
            session,
            business_id=context.business_id,
            request_key_hash=request_key_hash,
            request_fingerprint=request_fingerprint,
        )
        if replay is not None:
            if provider_reservation_id is not None:
                _release_campaign_provider_slot(session, provider_reservation_id)
                session.commit()
            return replay

        engine_input = _engine_payload(
            payload,
            product,
            business.default_profit_target_percentage,
            business.max_automatic_discount_percentage,
            analyses,
        )
        try:
            recommendation = generate_campaign_recommendation(
                engine_input
            )
        except CampaignInputError as exc:
            if provider_reservation_id is not None:
                _release_campaign_provider_slot(session, provider_reservation_id)
                session.commit()
            raise HTTPException(
                status_code=422,
                detail=[
                    {"field": issue.field, "message": issue.message}
                    for issue in exc.issues
                ],
            ) from exc

        result = recommendation.to_dict()
        result["demo_mode"] = payload.demo_mode
        result["analysis_mode"] = payload.analysis_mode.value
        _attach_analysis_metadata(result, analyses)
        analysis_charge = (
            not payload.demo_mode
            and analyses.sources.get("image_analysis") == "provider"
            and campaign_analysis_would_be_charged()
            and recommendation.mode != "preview"
        )
        if analysis_charge:
            # Re-check atomically under the workspace lock; the usage event is
            # written by persist_analysis_run below.
            _ensure_campaign_usage_available(
                context,
                session,
                include_image_analysis=True,
            )
        analysis_run, _analysis_ledger = persist_analysis_run(
            session,
            business_id=context.business_id,
            product=product,
            image_version=image_version,
            actor_user_id=context.user_id,
            trigger_source="campaign",
            analysis_mode=payload.analysis_mode.value,
            input_snapshot=analysis_input_snapshot,
            image_analysis=analyses.image_analysis,
            ml_prediction=(
                analyses.ml_prediction.model_dump(mode="json")
                if analyses.ml_prediction is not None
                else None
            ),
            sources=analyses.sources,
            model_versions=analyses.model_versions,
            warnings=analyses.warnings,
            provider_latency_ms=analyses.provider_latency_ms,
            charge=analysis_charge,
            cache_source_run_id=cache_source_run_id,
        )
        result["analysis_run_id"] = str(analysis_run.id)
        if recommendation.mode == "preview":
            if provider_reservation_id is not None:
                _release_campaign_provider_slot(session, provider_reservation_id)
            session.commit()
            return result

        if provider_reservation_id is not None:
            _finalize_campaign_provider_slot(session, provider_reservation_id)
        else:
            _reserve_campaign_usage(
                context,
                session,
                include_image_analysis=False,
            )
        decision = (
            recommendation.final_decision
            or recommendation.system_recommendation
        )
        is_system_final = (
            decision is not None
            and decision.source is not None
            and decision.source.value == "system"
        )
        result["selected_decision_rank"] = 1 if is_system_final else None
        result["selected_recommendation"] = {
            "selection": "main" if is_system_final else "user_override",
            "alternative_rank": None,
        }
        main_metrics = _main_recommendation_metrics(
            engine_input,
            result,
            is_system_final=is_system_final,
        )
        selection_catalog = {
            "main": {
                "decision": deepcopy(result.get("system_recommendation")),
                **main_metrics,
            },
            "alternatives": deepcopy(
                result.get("alternative_recommendations", [])
            ),
        }
        if not is_system_final and isinstance(
            result.get("final_decision"),
            dict,
        ):
            selection_catalog["user_override"] = {
                "decision": deepcopy(result["final_decision"]),
                "decision_score": result.get("decision_score"),
                "estimated_additional_revenue": result.get(
                    "estimated_additional_revenue"
                ),
            }
        result["main_recommendation_metrics"] = deepcopy(main_metrics)
        campaign = Campaign(
            business_id=context.business_id,
            product_id=product.id,
            recommendation_request_key_hash=request_key_hash,
            status=recommendation.status,
            discount_type=(decision.discount.discount_type.value if decision else None),
            discount_value=(
                Decimal(str(decision.discount.value)) if decision else None
            ),
            discounted_price=(
                Decimal(str(decision.discounted_price)) if decision else None
            ),
            owner_override=(
                decision is not None
                and decision.source is not None
                and decision.source.value == "user_override"
            ),
            goals=result["effective_settings"]["goals"],
            decision_details={
                **result,
                "_engine_input": engine_input,
                "_selection_catalog": selection_catalog,
                "_recommendation_request_fingerprint": request_fingerprint,
                "_initial_recommendation_result": deepcopy(result),
            },
        )
        session.add(campaign)
        session.flush()
        session.add(
            CampaignAnalysisLink(
                campaign_id=campaign.id,
                analysis_run_id=analysis_run.id,
            )
        )
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="campaign.recommendation_created",
                entity_type="campaign",
                entity_id=campaign.id,
                details={
                    "status": recommendation.status,
                    "demo_mode": payload.demo_mode,
                    "analysis_sources": analyses.sources,
                },
            )
        )
        session.commit()
        result["campaign_id"] = str(campaign.id)
        return result


def _campaign_read(campaign: Campaign, product: Product) -> CampaignRead:
    public_details = {
        key: value
        for key, value in campaign.decision_details.items()
        if not key.startswith("_")
    }
    return CampaignRead(
        id=campaign.id,
        product_id=campaign.product_id,
        product_name=product.name,
        status=(
            effective_publication_status(campaign)
            if campaign.public_code
            else campaign.status
        ),
        discount_type=campaign.discount_type,
        discount_value=campaign.discount_value,
        discounted_price=campaign.discounted_price,
        owner_override=campaign.owner_override,
        public_code=campaign.public_code,
        published_at=campaign.published_at,
        qr_view_count=campaign.qr_view_count,
        redemption_count=campaign.redemption_count,
        sold_quantity=campaign.sold_quantity,
        realized_revenue=campaign.realized_revenue,
        performance_notes=campaign.performance_notes,
        goals=campaign.goals,
        decision_details=public_details,
        created_at=campaign.created_at,
        updated_at=campaign.updated_at,
    )


@router.get("", response_model=list[CampaignRead])
def list_campaigns(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[CampaignRead]:
    """List workspace campaigns within the active plan's history window."""

    plan = _active_plan(
        context, session, allow_pending_verification=True
    )
    statement = select(Campaign).where(Campaign.business_id == context.business_id)
    if plan.history_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=plan.history_days)
        statement = statement.where(Campaign.created_at >= cutoff)
    campaigns = session.exec(
        statement.order_by(Campaign.created_at.desc(), Campaign.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    result: list[CampaignRead] = []
    for campaign in campaigns:
        product = session.exec(
            select(Product).where(
                Product.id == campaign.product_id,
                Product.business_id == context.business_id,
            )
        ).first()
        if product is not None:
            result.append(_campaign_read(campaign, product))
    return result


@router.post("/{campaign_id}/override", response_model=CampaignRead)
def override_campaign(
    campaign_id: UUID,
    payload: CampaignOverrideCreate,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignRead:
    """Persist a deliberate manual decision without consuming another quota."""

    require_editor(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_campaign_role(context, session)
        campaign = session.exec(
            select(Campaign).where(
                Campaign.id == campaign_id,
                Campaign.business_id == context.business_id,
            )
        ).first()
        if campaign is None:
            raise HTTPException(status_code=404, detail="Kampanya bulunamadı.")
        product = session.exec(
            select(Product).where(
                Product.id == campaign.product_id,
                Product.business_id == context.business_id,
            )
        ).first()
        if product is None:
            raise HTTPException(status_code=409, detail="Kampanyanın ürünü bulunamadı.")
        engine_input = campaign.decision_details.get("_engine_input")
        if not isinstance(engine_input, dict):
            raise HTTPException(
                status_code=409,
                detail="Bu eski kampanya sonradan override için gerekli girdileri içermiyor.",
            )
        override_input = {
            **engine_input,
            "campaign_request": {
                **engine_input["campaign_request"],
                "manual_discount": {
                    "discount_type": payload.discount_type.value,
                    "value": float(payload.value),
                },
            },
        }
        try:
            recommendation = generate_campaign_recommendation(override_input)
        except CampaignInputError as exc:
            raise HTTPException(
                status_code=422,
                detail=[
                    {"field": issue.field, "message": issue.message}
                    for issue in exc.issues
                ],
            ) from exc
        final_decision = recommendation.final_decision
        if final_decision is None or final_decision.source.value != "user_override":
            raise HTTPException(
                status_code=422,
                detail="Manuel indirim temel fiyat kurallarını ihlal ettiği için uygulanamadı.",
            )
        result = recommendation.to_dict()
        result["demo_mode"] = bool(
            campaign.decision_details.get("demo_mode", False)
        )
        result["selected_decision_rank"] = None
        result["selected_recommendation"] = {
            "selection": "user_override",
            "alternative_rank": None,
        }
        selection_catalog = deepcopy(
            campaign.decision_details.get("_selection_catalog")
        )
        if not isinstance(selection_catalog, dict):
            selection_catalog = {
                "main": {
                    "decision": deepcopy(result.get("system_recommendation")),
                    "decision_score": result.get("decision_score"),
                    "estimated_additional_revenue": result.get(
                        "estimated_additional_revenue"
                    ),
                },
                "alternatives": deepcopy(
                    result.get("alternative_recommendations", [])
                ),
            }
        main = selection_catalog.get("main")
        alternatives = selection_catalog.get("alternatives")
        if isinstance(main, dict) and isinstance(main.get("decision"), dict):
            result["system_recommendation"] = deepcopy(main["decision"])
            result["main_recommendation_metrics"] = {
                "decision_score": main.get("decision_score"),
                "estimated_additional_revenue": main.get(
                    "estimated_additional_revenue"
                ),
            }
        if isinstance(alternatives, list):
            result["alternative_recommendations"] = deepcopy(alternatives)
        selection_catalog["user_override"] = {
            "decision": deepcopy(result["final_decision"]),
            "decision_score": result.get("decision_score"),
            "estimated_additional_revenue": result.get(
                "estimated_additional_revenue"
            ),
        }
        campaign.status = (
            campaign.status if campaign.public_code else recommendation.status
        )
        campaign.discount_type = final_decision.discount.discount_type.value
        campaign.discount_value = Decimal(str(final_decision.discount.value))
        campaign.discounted_price = Decimal(str(final_decision.discounted_price))
        campaign.owner_override = True
        campaign.decision_details = {
            **result,
            "_engine_input": override_input,
            "_selection_catalog": selection_catalog,
            **(
                {
                    "_recommendation_request_fingerprint": campaign.decision_details[
                        "_recommendation_request_fingerprint"
                    ]
                }
                if "_recommendation_request_fingerprint"
                in campaign.decision_details
                else {}
            ),
            **(
                {
                    "_initial_recommendation_result": campaign.decision_details[
                        "_initial_recommendation_result"
                    ]
                }
                if "_initial_recommendation_result" in campaign.decision_details
                else {}
            ),
        }
        campaign.updated_at = datetime.now(timezone.utc)
        session.add(campaign)
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="campaign.override_applied",
                entity_type="campaign",
                entity_id=campaign.id,
                details={
                    "discount_type": campaign.discount_type,
                    "discount_value": float(campaign.discount_value),
                },
            )
        )
        session.commit()
        session.refresh(campaign)
        return _campaign_read(campaign, product)


def _owned_campaign(
    campaign_id: UUID, context: WorkspaceContext, session: SessionDep
) -> Campaign:
    campaign = session.exec(
        select(Campaign).where(
            Campaign.id == campaign_id,
            Campaign.business_id == context.business_id,
        )
    ).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Kampanya bulunamadı.")
    return campaign


def _campaign_product(campaign: Campaign, session: SessionDep) -> Product:
    product = session.exec(
        select(Product).where(
            Product.id == campaign.product_id,
            Product.business_id == campaign.business_id,
        )
    ).first()
    if product is None:
        raise HTTPException(status_code=409, detail="Kampanyanın ürünü bulunamadı.")
    return product


@router.post(
    "/{campaign_id}/selection",
    response_model=CampaignRead,
)
def select_campaign_recommendation(
    campaign_id: UUID,
    payload: CampaignRecommendationSelection,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignRead:
    """Select the main, a ranked alternative, or the saved manual decision."""

    require_editor(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_campaign_role(context, session)
        campaign = _owned_campaign(campaign_id, context, session)
        product = _campaign_product(campaign, session)
        details = deepcopy(campaign.decision_details)

        catalog = details.get("_selection_catalog")
        if not isinstance(catalog, dict):
            catalog = {
                "main": {
                    "decision": deepcopy(details.get("system_recommendation")),
                    "decision_score": details.get("decision_score"),
                    "estimated_additional_revenue": details.get(
                        "estimated_additional_revenue"
                    ),
                },
                "alternatives": deepcopy(
                    details.get("alternative_recommendations", [])
                ),
            }
            details["_selection_catalog"] = catalog

        selected_rank: int | None = None
        if payload.selection is CampaignSelectionType.MAIN:
            selected = catalog.get("main")
        elif payload.selection is CampaignSelectionType.USER_OVERRIDE:
            selected = catalog.get("user_override")
        else:
            selected_rank = payload.alternative_rank
            alternatives = catalog.get("alternatives")
            selected = next(
                (
                    item
                    for item in alternatives
                    if isinstance(item, dict) and item.get("rank") == selected_rank
                ),
                None,
            ) if isinstance(alternatives, list) else None

        if not isinstance(selected, dict):
            raise HTTPException(status_code=404, detail="Seçilen kampanya önerisi bulunamadı.")
        decision = selected.get("decision")
        if not isinstance(decision, dict) or not decision.get("can_apply"):
            raise HTTPException(status_code=409, detail="Seçilen kampanya kararı uygulanabilir değil.")
        discount = decision.get("discount")
        if not isinstance(discount, dict):
            raise HTTPException(status_code=409, detail="Seçilen kampanyanın indirim bilgisi eksik.")
        try:
            discount_type = str(discount["discount_type"])
            discount_value = Decimal(str(discount["value"]))
            discounted_price = Decimal(str(decision["discounted_price"]))
        except (KeyError, InvalidOperation, TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=409,
                detail="Seçilen kampanyanın tutar bilgileri geçersiz.",
            ) from exc

        details["final_decision"] = deepcopy(decision)
        details["decision_score"] = selected.get("decision_score")
        details["estimated_additional_revenue"] = selected.get(
            "estimated_additional_revenue"
        )
        details["selected_recommendation"] = {
            "selection": payload.selection.value,
            "alternative_rank": selected_rank,
        }
        details["selected_decision_rank"] = (
            1
            if payload.selection is CampaignSelectionType.MAIN
            else selected_rank
        )
        campaign.decision_details = details
        campaign.discount_type = discount_type
        campaign.discount_value = discount_value
        campaign.discounted_price = discounted_price
        campaign.owner_override = (
            payload.selection is CampaignSelectionType.USER_OVERRIDE
        )
        campaign.status = (
            effective_publication_status(campaign)
            if campaign.public_code
            else str(details.get("status") or "recommended")
        )
        campaign.updated_at = datetime.now(timezone.utc)
        session.add(campaign)
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="campaign.recommendation_selected",
                entity_type="campaign",
                entity_id=campaign.id,
                details={
                    "selection": payload.selection.value,
                    "alternative_rank": selected_rank,
                },
            )
        )
        session.commit()
        session.refresh(campaign)
        return _campaign_read(campaign, product)


def _refresh_publication_statuses(
    context: WorkspaceContext, session: SessionDep
) -> None:
    campaigns = session.exec(
        select(Campaign).where(
            Campaign.business_id == context.business_id,
            Campaign.public_code.is_not(None),
            Campaign.status.in_(["active", "scheduled"]),
        )
    ).all()
    for campaign in campaigns:
        status = effective_publication_status(campaign)
        if status != campaign.status:
            campaign.status = status
            campaign.updated_at = datetime.now(timezone.utc)
            session.add(campaign)
    session.flush()


@router.post("/{campaign_id}/publish", response_model=CampaignPublicationRead)
def publish_campaign(
    campaign_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignPublicationRead:
    """Publish one public link and QR image for an applicable decision."""

    require_editor(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_campaign_role(context, session)
        campaign = _owned_campaign(campaign_id, context, session)
        product = _campaign_product(campaign, session)
        decision = campaign.decision_details.get("final_decision")
        if not isinstance(decision, dict) or not decision.get("can_apply"):
            raise HTTPException(
                status_code=409,
                detail="Uygulanabilir son karar olmadan kampanya yayınlanamaz.",
            )
        is_new_publication = campaign.public_code is None
        if is_new_publication:
            _refresh_publication_statuses(context, session)
            plan = _active_plan(context, session)
            active_count = int(
                session.exec(
                    select(func.count()).select_from(Campaign).where(
                        Campaign.business_id == context.business_id,
                        Campaign.public_code.is_not(None),
                        Campaign.status.in_(["active", "scheduled"]),
                    )
                ).one()
                or 0
            )
            if active_count >= plan.active_qr_campaign_limit:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"{plan.name} planının {plan.active_qr_campaign_limit} "
                        "aktif QR kampanyası limiti doldu."
                    ),
                )
            campaign.public_code = secrets.token_urlsafe(24)
            campaign.published_at = datetime.now(timezone.utc)
        campaign.status = effective_publication_status(campaign)
        campaign.updated_at = datetime.now(timezone.utc)
        session.add(campaign)
        if is_new_publication:
            session.add(
                ActivityLog(
                    business_id=context.business_id,
                    actor_user_id=context.user_id,
                    action="campaign.published",
                    entity_type="campaign",
                    entity_id=campaign.id,
                    details={"status": campaign.status},
                )
            )
        session.commit()
        session.refresh(campaign)
        return publication_read(campaign, product, business)


@router.get("/{campaign_id}/publication", response_model=CampaignPublicationRead)
def read_campaign_publication(
    campaign_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignPublicationRead:
    campaign = _owned_campaign(campaign_id, context, session)
    product = _campaign_product(campaign, session)
    business = session.get(Business, context.business_id)
    if business is None or campaign.public_code is None:
        raise HTTPException(status_code=404, detail="Yayınlanmış kampanya bulunamadı.")
    return publication_read(campaign, product, business)


@router.post("/{campaign_id}/redemptions", response_model=CampaignPerformanceRead)
def change_redemption(
    campaign_id: UUID,
    payload: CouponRedemptionChange,
    session: SessionDep,
    context: WorkspaceDep,
    idempotency_key: IdempotencyKey,
) -> CampaignPerformanceRead:
    require_editor(context)
    with workspace_write_lock(session, context.business_id):
        _require_fresh_campaign_role(context, session)
        campaign = _owned_campaign(campaign_id, context, session)
        key_hash = hash_durable_signal(
            "campaign-redemption-idempotency", idempotency_key
        )
        existing_request = session.exec(
            select(CampaignRedemptionRequest.id).where(
                CampaignRedemptionRequest.business_id == context.business_id,
                CampaignRedemptionRequest.actor_user_id == context.user_id,
                CampaignRedemptionRequest.campaign_id == campaign.id,
                CampaignRedemptionRequest.action == payload.action.value,
                CampaignRedemptionRequest.idempotency_key_hash == key_hash,
            )
        ).first()
        if existing_request is not None:
            return performance_read(campaign)
        if campaign.public_code is None:
            raise HTTPException(status_code=409, detail="Kampanya henüz yayınlanmadı.")
        if payload.action is RedemptionAction.REDEEM:
            if effective_publication_status(campaign) != "active":
                raise HTTPException(status_code=409, detail="Kupon şu anda kullanıma açık değil.")
            campaign.redemption_count += 1
            action = "campaign.coupon_redeemed"
        else:
            if campaign.redemption_count <= 0:
                raise HTTPException(status_code=409, detail="Geri alınacak kupon kullanımı yok.")
            campaign.redemption_count -= 1
            action = "campaign.coupon_redemption_reversed"
        session.add(
            CampaignRedemptionRequest(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                campaign_id=campaign.id,
                action=payload.action.value,
                idempotency_key_hash=key_hash,
            )
        )
        campaign.updated_at = datetime.now(timezone.utc)
        session.add(campaign)
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action=action,
                entity_type="campaign",
                entity_id=campaign.id,
                details={"redemption_count": campaign.redemption_count},
            )
        )
        session.commit()
        session.refresh(campaign)
        return performance_read(campaign)


@router.get("/{campaign_id}/performance", response_model=CampaignPerformanceRead)
def read_campaign_performance(
    campaign_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignPerformanceRead:
    return performance_read(_owned_campaign(campaign_id, context, session))


@router.patch("/{campaign_id}/performance", response_model=CampaignPerformanceRead)
def update_campaign_performance(
    campaign_id: UUID,
    payload: CampaignPerformanceUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> CampaignPerformanceRead:
    require_editor(context)
    with workspace_write_lock(session, context.business_id):
        _require_fresh_campaign_role(context, session)
        campaign = _owned_campaign(campaign_id, context, session)
        if campaign.public_code is None:
            raise HTTPException(
                status_code=409,
                detail="Performans yalnızca yayınlanmış kampanyaya kaydedilebilir.",
            )
        campaign.sold_quantity = payload.sold_quantity
        campaign.realized_revenue = payload.realized_revenue
        campaign.performance_notes = payload.notes
        campaign.updated_at = datetime.now(timezone.utc)
        session.add(campaign)
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action="campaign.performance_updated",
                entity_type="campaign",
                entity_id=campaign.id,
                details={
                    "sold_quantity": campaign.sold_quantity,
                    "realized_revenue": float(campaign.realized_revenue),
                },
            )
        )
        session.commit()
        session.refresh(campaign)
        return performance_read(campaign)
