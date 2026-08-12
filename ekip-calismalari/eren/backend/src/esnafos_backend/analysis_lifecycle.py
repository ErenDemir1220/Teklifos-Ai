"""Durable analysis audit, cache fallback, and future-ready quota policy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func
from sqlmodel import Session, select

from .analysis_contracts import ANALYSIS_CONTRACT_VERSION
from .config import (
    CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA,
    IMAGE_ANALYSIS_QUOTA_ENFORCED,
)
from .models import (
    AnalysisRun,
    AnalysisUsageLedger,
    PlanDefinition,
    Product,
    ProductImageVersion,
    UsageEvent,
)
from .product_image_service import (
    current_product_image_version,
    record_product_image_url_version,
)
from .schemas import CampaignImageAnalysisInput
from .subscription_service import current_subscription

CURRENT_ANALYSIS_CONTRACT_VERSION = ANALYSIS_CONTRACT_VERSION


@dataclass(frozen=True)
class CachedImageAnalysis:
    image_analysis: CampaignImageAnalysisInput
    model_versions: dict[str, str]
    source_run_id: UUID


def ensure_current_image_version(
    session: Session,
    product: Product,
    actor_user_id: UUID,
) -> ProductImageVersion | None:
    current = current_product_image_version(session, product.id)
    if current is not None or product.image_url is None:
        return current
    return record_product_image_url_version(session, product, actor_user_id)


def latest_cached_image_analysis(
    session: Session,
    *,
    business_id: UUID,
    product_id: UUID,
    image_version_id: UUID,
    requested_analysis_mode: str,
) -> CachedImageAnalysis | None:
    statement = (
        select(AnalysisRun)
        .where(
            AnalysisRun.business_id == business_id,
            AnalysisRun.product_id == product_id,
            AnalysisRun.product_image_version_id == image_version_id,
            AnalysisRun.status == "completed",
            AnalysisRun.image_analysis.is_not(None),
            AnalysisRun.contract_version == CURRENT_ANALYSIS_CONTRACT_VERSION,
        )
        .order_by(AnalysisRun.created_at.desc())
    )
    if requested_analysis_mode == "detailed":
        statement = statement.where(AnalysisRun.analysis_mode == "detailed")
    for cached in session.exec(statement).all():
        if cached.image_analysis is None:
            continue
        if cached.analysis_sources.get("image_analysis") != "provider":
            continue
        cv_version = cached.model_versions.get("cv")
        if not isinstance(cv_version, str) or not cv_version.strip():
            continue
        try:
            decoded = CampaignImageAnalysisInput.model_validate(cached.image_analysis)
        except ValidationError:
            continue
        if requested_analysis_mode == "detailed" and decoded.framing_score is None:
            continue
        return CachedImageAnalysis(
            image_analysis=decoded,
            model_versions={"cv": cv_version},
            source_run_id=cached.id,
        )
    return None


def decode_persisted_image_analysis(
    run: AnalysisRun,
) -> tuple[CampaignImageAnalysisInput | None, str | None]:
    """Decode durable JSON without allowing one legacy row to break history."""

    if run.image_analysis is None:
        return None, None
    if run.contract_version != CURRENT_ANALYSIS_CONTRACT_VERSION:
        return None, "unsupported_contract"
    try:
        return CampaignImageAnalysisInput.model_validate(run.image_analysis), None
    except ValidationError:
        return None, "invalid_contract"


def campaign_analysis_would_be_charged() -> bool:
    return (
        IMAGE_ANALYSIS_QUOTA_ENFORCED
        and CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA
    )


def product_analysis_would_be_charged(
    session: Session,
    image_version: ProductImageVersion,
) -> bool:
    if not IMAGE_ANALYSIS_QUOTA_ENFORCED or not image_version.credit_due:
        return False
    already_charged = session.exec(
        select(AnalysisUsageLedger.id).where(
            AnalysisUsageLedger.product_image_version_id == image_version.id,
            AnalysisUsageLedger.charged_quantity > 0,
        )
    ).first()
    return already_charged is None


def ensure_image_analysis_quota_available(
    session: Session,
    business_id: UUID,
) -> None:
    subscription = current_subscription(session, business_id, {"active"})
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
    used = int(
        session.exec(
            select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                UsageEvent.business_id == business_id,
                UsageEvent.metric == "image_analysis",
                UsageEvent.created_at >= period_start,
            )
        ).one()
        or 0
    )
    if used >= plan.monthly_image_analysis_limit:
        raise HTTPException(
            status_code=403,
            detail=(
                f"{plan.name} planının aylık "
                f"{plan.monthly_image_analysis_limit} görsel analiz limiti doldu."
            ),
        )


def persist_analysis_run(
    session: Session,
    *,
    business_id: UUID,
    product: Product,
    image_version: ProductImageVersion | None,
    actor_user_id: UUID,
    trigger_source: str,
    analysis_mode: str,
    input_snapshot: dict[str, Any],
    image_analysis: CampaignImageAnalysisInput | None,
    ml_prediction: dict[str, Any] | None,
    sources: dict[str, str],
    model_versions: dict[str, str],
    warnings: tuple[str, ...] | list[str],
    provider_latency_ms: int,
    charge: bool,
    cache_source_run_id: UUID | None = None,
) -> tuple[AnalysisRun, AnalysisUsageLedger]:
    failed_source = next(
        (
            source
            for source in sources.values()
            if source in {
                "provider_failed",
                "disabled",
                "missing_product_image",
                "blocked_by_image_analysis",
                "stale_input_discarded",
                "unsupported_contract",
            }
        ),
        None,
    )
    status = "completed" if image_analysis is not None or ml_prediction is not None else "failed"
    now = datetime.now(timezone.utc)
    warning_list = [str(item) for item in warnings]
    persisted_input_snapshot = dict(input_snapshot)
    if cache_source_run_id is not None:
        persisted_input_snapshot["_analysis_provenance"] = {
            "cached_from_analysis_run_id": str(cache_source_run_id),
        }
    run = AnalysisRun(
        business_id=business_id,
        product_id=product.id,
        product_image_version_id=(image_version.id if image_version else None),
        requested_by_user_id=actor_user_id,
        trigger_source=trigger_source,
        analysis_mode=analysis_mode,
        status=status,
        input_snapshot=persisted_input_snapshot,
        image_analysis=(
            image_analysis.model_dump(mode="json")
            if image_analysis is not None
            else None
        ),
        ml_prediction=ml_prediction,
        analysis_sources=dict(sources),
        model_versions=dict(model_versions),
        provider_latency_ms=max(0, provider_latency_ms),
        error_code=failed_source,
        error_message=(" ".join(warning_list)[:500] or None),
        warnings=warning_list,
        completed_at=now,
    )
    session.add(run)
    session.flush()

    if charge:
        policy_code = "shared_image_quota_v1"
        reason = (
            "campaign_analysis_future_policy"
            if trigger_source == "campaign"
            else "third_image_change"
        )
        charged_quantity = 1
        session.add(
            UsageEvent(
                business_id=business_id,
                actor_user_id=actor_user_id,
                metric="image_analysis",
                quantity=charged_quantity,
            )
        )
    else:
        charged_quantity = 0
        if trigger_source == "campaign":
            policy_code = "campaign_analysis_free_mvp_v1"
            reason = "campaign_analysis_is_free"
        elif image_version is not None and image_version.credit_due:
            if IMAGE_ANALYSIS_QUOTA_ENFORCED:
                policy_code = "third_change_not_charged_v1"
                reason = (
                    "image_version_credit_already_recorded"
                    if sources.get("image_analysis") == "provider"
                    else "analysis_did_not_return_a_billable_provider_result"
                )
            else:
                policy_code = "third_change_deferred_v1"
                reason = "quota_enforcement_disabled"
        else:
            policy_code = "image_change_cycle_v1"
            reason = "no_credit_due_for_this_image_version"

    ledger = AnalysisUsageLedger(
        business_id=business_id,
        analysis_run_id=run.id,
        product_image_version_id=(image_version.id if image_version else None),
        charged_quantity=charged_quantity,
        policy_code=policy_code,
        reason=reason,
    )
    session.add(ledger)
    session.flush()
    return run, ledger
