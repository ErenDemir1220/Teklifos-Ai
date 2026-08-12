"""Business privacy choices that are optional and auditable."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ..dependencies import SessionDep, WorkspaceDep, require_admin
from ..models import ActivityLog, BusinessMembership, ModelTrainingConsentEvent
from ..privacy_service import (
    MODEL_TRAINING_NOTICE,
    MODEL_TRAINING_NOTICE_SHA256,
    MODEL_TRAINING_POLICY_VERSION,
    MODEL_TRAINING_SCOPES,
    consent_matches_current_policy,
    latest_training_consent,
)
from ..schemas import (
    MembershipRole,
    ModelTrainingConsentRead,
    ModelTrainingConsentUpdate,
)
from ..workspace_transactions import workspace_write_lock

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])


def _consent_read(event: ModelTrainingConsentEvent | None) -> ModelTrainingConsentRead:
    granted = consent_matches_current_policy(event)
    return ModelTrainingConsentRead(
        granted=granted,
        renewal_required=(
            event is not None and event.decision == "granted" and not granted
        ),
        policy_version=MODEL_TRAINING_POLICY_VERSION,
        notice_sha256=MODEL_TRAINING_NOTICE_SHA256,
        scopes=list(MODEL_TRAINING_SCOPES),
        notice=MODEL_TRAINING_NOTICE,
        decided_at=event.created_at if granted or event is not None and event.decision == "revoked" else None,
        decided_by_user_id=(
            event.actor_user_id
            if granted or event is not None and event.decision == "revoked"
            else None
        ),
    )


@router.get("/model-training-consent", response_model=ModelTrainingConsentRead)
def read_model_training_consent(
    session: SessionDep,
    context: WorkspaceDep,
) -> ModelTrainingConsentRead:
    return _consent_read(latest_training_consent(session, context.business_id))


@router.post("/model-training-consent", response_model=ModelTrainingConsentRead)
def update_model_training_consent(
    payload: ModelTrainingConsentUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> ModelTrainingConsentRead:
    require_admin(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        # Re-read by scope instead of trusting the role captured at token time.
        membership = session.exec(
            select(BusinessMembership).where(
                BusinessMembership.business_id == context.business_id,
                BusinessMembership.user_id == context.user_id,
                BusinessMembership.is_active.is_(True),
            )
        ).first()
        if membership is None or membership.role != MembershipRole.ADMIN.value:
            raise HTTPException(
                status_code=403,
                detail="Model geliştirme iznini yalnız güncel işletme yöneticisi değiştirebilir.",
            )

        current = latest_training_consent(session, context.business_id)
        wanted_decision = "granted" if payload.granted else "revoked"
        if payload.granted and (
            payload.policy_version != MODEL_TRAINING_POLICY_VERSION
            or payload.notice_sha256 != MODEL_TRAINING_NOTICE_SHA256
        ):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "CONSENT_POLICY_CHANGED",
                    "message": (
                        "Model geliştirme izin metni değişti. Güncel metni okuyup "
                        "yeniden onaylayın."
                    ),
                    "policy_version": MODEL_TRAINING_POLICY_VERSION,
                    "notice_sha256": MODEL_TRAINING_NOTICE_SHA256,
                },
            )
        if (
            current is not None
            and current.decision == wanted_decision
            and current.policy_version == MODEL_TRAINING_POLICY_VERSION
            and current.notice_sha256 == MODEL_TRAINING_NOTICE_SHA256
            and current.scopes == list(MODEL_TRAINING_SCOPES)
        ):
            return _consent_read(current)

        event = ModelTrainingConsentEvent(
            business_id=context.business_id,
            actor_user_id=context.user_id,
            decision=wanted_decision,
            policy_version=MODEL_TRAINING_POLICY_VERSION,
            notice_sha256=MODEL_TRAINING_NOTICE_SHA256,
            scopes=list(MODEL_TRAINING_SCOPES),
        )
        session.add(event)
        session.flush()
        session.add(
            ActivityLog(
                business_id=context.business_id,
                actor_user_id=context.user_id,
                action=f"privacy.model_training_consent_{wanted_decision}",
                entity_type="model_training_consent",
                entity_id=event.id,
                details={
                    "policy_version": MODEL_TRAINING_POLICY_VERSION,
                    "scopes": list(MODEL_TRAINING_SCOPES),
                },
            )
        )
        session.commit()
        session.refresh(event)
        return _consent_read(event)
