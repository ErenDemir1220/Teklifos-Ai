"""Idempotent orchestration for explainable TEKLIFOS estimations."""

from __future__ import annotations

import json
from hashlib import sha256
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models import ActivityLog
from ..security import hash_durable_signal
from ..workspace_transactions import workspace_write_lock
from .catalog_service import list_catalog
from .duration import estimate_duration
from .errors import TeklifosError
from .image_service import current_request_image
from .models import (
    Estimation,
    ImageAssessment,
    ServiceCatalogItem,
    ServiceRequest,
    TeklifosIdempotencyRecord,
)
from .permissions import require_fresh_write_role
from .pricing import CatalogMatch, estimate_price, match_catalog_item
from .repositories import get_idempotency_record
from .schemas import EstimationRead
from .services import read_service_request
from .status_service import apply_status_transition
from .urgency import difficulty_score, safety_score, urgency_score

RULE_VERSION = "1.0"


def _key_hash(business_id: UUID, user_id: UUID, key: str) -> str:
    return hash_durable_signal(
        "teklifos-estimation-idempotency",
        f"{business_id}:{user_id}:{key}",
    )


def _latest_photo_assessment(
    session: Session,
    request_id: UUID,
) -> ImageAssessment | None:
    image = current_request_image(session, request_id)
    if image is None:
        return None
    return session.exec(
        select(ImageAssessment)
        .where(
            ImageAssessment.service_request_id == request_id,
            ImageAssessment.request_image_id == image.id,
        )
        .order_by(ImageAssessment.created_at.desc(), ImageAssessment.id.desc())
    ).first()


def _input_fingerprint(
    request: ServiceRequest,
    match: CatalogMatch,
    assessment: ImageAssessment | None,
) -> str:
    payload = {
        "request": request.model_dump(
            mode="json",
            exclude={"status", "created_at", "updated_at"},
        ),
        "catalog": (
            {
                "id": str(match.item.id),
                "updated_at": match.item.updated_at.isoformat(),
                "minimum_price": str(match.item.minimum_price),
                "maximum_price": str(match.item.maximum_price),
                "minimum_duration_minutes": match.item.minimum_duration_minutes,
                "maximum_duration_minutes": match.item.maximum_duration_minutes,
            }
            if match.item is not None
            else None
        ),
        "assessment": (
            {
                "id": str(assessment.id),
                "status": assessment.status,
                "photo_sufficient": assessment.photo_sufficient,
            }
            if assessment is not None
            else None
        ),
        "rule_version": RULE_VERSION,
    }
    canonical = json.dumps(payload, default=str, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def _replay_estimation(
    record: TeklifosIdempotencyRecord,
    fingerprint: str,
) -> EstimationRead:
    if record.request_fingerprint != fingerprint:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_KEY_CONFLICT",
            "Idempotency-Key farklı bir analiz girdisi için daha önce kullanılmış.",
        )
    try:
        return EstimationRead.model_validate(record.response_snapshot)
    except (TypeError, ValidationError) as exc:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_REPLAY_FAILED",
            "Önceki analiz sonucu güvenli biçimde tekrar oynatılamıyor.",
        ) from exc


def _confidence_score(
    match_level: str,
    assessment: ImageAssessment | None,
    *,
    liquid_contact: bool,
    safety_level: str,
) -> int:
    score = {
        "model": 90,
        "brand": 82,
        "device": 72,
        "fault": 60,
        "none": 20,
    }[match_level]
    if assessment is None or assessment.status != "completed":
        score -= 10
    elif assessment.photo_sufficient is True:
        score += 5
    elif assessment.photo_sufficient is False:
        score -= 30
    if liquid_contact:
        score -= 15
    if safety_level == "critical":
        score -= 10
    return max(0, min(score, 100))


def _build_estimation(
    *,
    request: ServiceRequest,
    user_id: UUID,
    match: CatalogMatch,
    assessment: ImageAssessment | None,
) -> Estimation:
    pricing = estimate_price(request, match)
    urgency = urgency_score(request)
    safety = safety_score(request)
    difficulty = difficulty_score(request)
    duration = estimate_duration(
        match.item,
        difficulty_score=difficulty.score,
        safety_level=safety.level,
    )
    photo_sufficient = (
        assessment.photo_sufficient
        if assessment is not None and assessment.status == "completed"
        else None
    )
    warnings: list[str] = []
    if safety.level != "low":
        warnings.extend(safety.reasons)
    if assessment is None:
        warnings.append(
            "Güncel fotoğraf kalite değerlendirmesi yok; sonuç talep ve katalog verisine dayanır."
        )
    elif assessment.status == "failed":
        warnings.append("Son fotoğraf kalite ölçümü başarısız; manuel görsel inceleme gerekir.")
    elif assessment.photo_sufficient is False:
        warnings.append("Fotoğraf teknik olarak yetersiz; yeni fotoğraf yüklenmelidir.")
    if pricing.minimum_price is None:
        warnings.append(pricing.reason)

    requires_manual_review = (
        pricing.requires_manual_review
        or photo_sufficient is False
        or safety.level == "critical"
    )
    return Estimation(
        business_id=request.business_id,
        service_request_id=request.id,
        catalog_item_id=match.item.id if match.item is not None else None,
        photo_assessment_id=assessment.id if assessment is not None else None,
        requested_by_user_id=user_id,
        rule_version=RULE_VERSION,
        catalog_match_level=match.level,
        minimum_price=pricing.minimum_price,
        maximum_price=pricing.maximum_price,
        minimum_duration_minutes=duration.minimum_minutes,
        maximum_duration_minutes=duration.maximum_minutes,
        urgency_score=urgency.score,
        urgency_level=urgency.level,
        safety_score=safety.score,
        safety_level=safety.level,
        difficulty_score=difficulty.score,
        difficulty_level=difficulty.level,
        confidence_score=_confidence_score(
            match.level,
            assessment,
            liquid_contact=request.liquid_contact,
            safety_level=safety.level,
        ),
        requires_manual_review=requires_manual_review,
        photo_sufficient=photo_sufficient,
        reasons=[
            match.reason,
            pricing.reason,
            duration.reason,
            *urgency.reasons,
            *difficulty.reasons,
        ],
        warnings=list(dict.fromkeys(warnings)),
    )


def create_estimation(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    request_id: UUID,
    idempotency_key: str,
) -> tuple[EstimationRead, bool]:
    operation = "estimation.create"
    key_hash = _key_hash(business_id, user_id, idempotency_key)
    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
            require_fresh_write_role(session, business_id, user_id)
            request = read_service_request(session, business_id, request_id)
            items: list[ServiceCatalogItem] = list_catalog(
                session,
                business_id,
                include_inactive=False,
            )
            match = match_catalog_item(request, items)
            assessment = _latest_photo_assessment(session, request.id)
            fingerprint = _input_fingerprint(request, match, assessment)
            stored = get_idempotency_record(
                session,
                business_id,
                user_id,
                operation,
                key_hash,
            )
            if stored is not None:
                return _replay_estimation(stored, fingerprint), True

            estimation = _build_estimation(
                request=request,
                user_id=user_id,
                match=match,
                assessment=assessment,
            )
            session.add(estimation)
            session.flush()
            if request.status == "NEW":
                apply_status_transition(
                    session,
                    request,
                    user_id,
                    "ANALYZED",
                    "Kural tabanlı analiz tamamlandı.",
                )
            snapshot = EstimationRead.model_validate(estimation)
            session.add(
                TeklifosIdempotencyRecord(
                    business_id=business_id,
                    actor_user_id=user_id,
                    operation=operation,
                    idempotency_key_hash=key_hash,
                    request_fingerprint=fingerprint,
                    resource_type="estimation",
                    resource_id=estimation.id,
                    response_snapshot=snapshot.model_dump(mode="json"),
                )
            )
            session.add(
                ActivityLog(
                    business_id=business_id,
                    actor_user_id=user_id,
                    action="teklifos.estimation.created",
                    entity_type="estimation",
                    entity_id=estimation.id,
                    details={
                        "service_request_id": str(request.id),
                        "catalog_match_level": estimation.catalog_match_level,
                        "requires_manual_review": estimation.requires_manual_review,
                    },
                )
            )
            session.commit()
            return snapshot, False
    except IntegrityError as exc:
        session.rollback()
        stored = get_idempotency_record(
            session,
            business_id,
            user_id,
            operation,
            key_hash,
        )
        if stored is not None:
            request = read_service_request(session, business_id, request_id)
            match = match_catalog_item(
                request,
                list_catalog(session, business_id, include_inactive=False),
            )
            assessment = _latest_photo_assessment(session, request.id)
            return _replay_estimation(
                stored,
                _input_fingerprint(request, match, assessment),
            ), True
        raise TeklifosError(
            409,
            "ESTIMATION_CREATE_CONFLICT",
            "Analiz eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc


def list_estimations(
    session: Session,
    business_id: UUID,
    request_id: UUID,
) -> list[Estimation]:
    read_service_request(session, business_id, request_id)
    return list(
        session.exec(
            select(Estimation)
            .where(
                Estimation.business_id == business_id,
                Estimation.service_request_id == request_id,
            )
            .order_by(Estimation.created_at.desc(), Estimation.id.desc())
        ).all()
    )
