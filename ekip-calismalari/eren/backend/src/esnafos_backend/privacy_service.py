"""Versioned, append-only consent for optional secondary model improvement."""

from __future__ import annotations

from hashlib import sha256
from uuid import UUID

from sqlmodel import Session, select

from .models import ModelTrainingConsentEvent

MODEL_TRAINING_POLICY_VERSION = "2026-07-21-v1"
MODEL_TRAINING_SCOPES = (
    "product_images",
    "analysis_results",
    "campaign_outcomes",
)
MODEL_TRAINING_NOTICE = (
    "İzin verirseniz ürün görselleriniz, doğrulanmış analiz sonuçlarınız ve "
    "kampanya performans verileriniz EsnafOS AI modellerini geliştirmek için "
    "kullanılabilir. Bu izin hizmeti kullanmak için zorunlu değildir ve daha "
    "sonra geri alınabilir. İzin verilmezse veriler yalnız talep ettiğiniz "
    "ürün analizi ve kampanya hizmetini sunmak için işlenir."
)
MODEL_TRAINING_NOTICE_SHA256 = sha256(
    MODEL_TRAINING_NOTICE.encode("utf-8")
).hexdigest()


def latest_training_consent(
    session: Session,
    business_id: UUID,
) -> ModelTrainingConsentEvent | None:
    return session.exec(
        select(ModelTrainingConsentEvent)
        .where(ModelTrainingConsentEvent.business_id == business_id)
        .order_by(
            ModelTrainingConsentEvent.created_at.desc(),
            ModelTrainingConsentEvent.id.desc(),
        )
    ).first()


def training_consent_is_granted(
    session: Session,
    business_id: UUID,
) -> bool:
    latest = latest_training_consent(session, business_id)
    return consent_matches_current_policy(latest)


def consent_matches_current_policy(
    event: ModelTrainingConsentEvent | None,
) -> bool:
    """Return true only for an explicit grant of the exact current notice."""

    return (
        event is not None
        and event.decision == "granted"
        and event.policy_version == MODEL_TRAINING_POLICY_VERSION
        and event.notice_sha256 == MODEL_TRAINING_NOTICE_SHA256
        and event.scopes == list(MODEL_TRAINING_SCOPES)
    )
