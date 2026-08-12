"""Verification challenges and one-free-workspace activation rules."""

from __future__ import annotations

import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from .config import (
    VERIFICATION_MAX_ATTEMPTS,
    VERIFICATION_REQUESTS_PER_HOUR,
)
from .delivery import deliver_verification
from .models import (
    Business,
    BusinessSubscription,
    FreeTrialClaim,
    UserAccount,
    VerificationChallenge,
    VerifiedPhoneIdentity,
)
from .schemas import VerificationDispatchRead, VerificationStatusRead
from .security import (
    hash_phone_claim,
    hash_phone_identity,
    hash_verification_secret,
    serialized_quota,
)
from .subscription_service import subscription_is_current


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _verification_status(session: Session, user: UserAccount) -> VerificationStatusRead:
    free_subscriptions = session.exec(
        select(BusinessSubscription)
        .join(Business, Business.id == BusinessSubscription.business_id)
        .where(
            Business.admin_user_id == user.id,
            BusinessSubscription.plan_code == "free",
        )
    ).all()
    active_subscription = next(
        (
            subscription
            for subscription in free_subscriptions
            if subscription_is_current(subscription, {"active"})
        ),
        None,
    )
    return VerificationStatusRead(
        email_verified=user.email_verified_at is not None,
        phone_verified=user.phone_verified_at is not None,
        free_plan_activated=active_subscription is not None,
    )


def _reserve_verification_challenge(
    session: Session,
    user: UserAccount,
    channel: str,
    secret: str,
    expires_at: datetime,
) -> VerificationChallenge:
    """Atomically consume one hourly delivery slot before provider I/O."""

    with serialized_quota(session, f"verification:{user.id}:{channel}"):
        recent_count = session.exec(
            select(func.count()).select_from(VerificationChallenge).where(
                VerificationChallenge.user_id == user.id,
                VerificationChallenge.channel == channel,
                VerificationChallenge.created_at >= _now() - timedelta(hours=1),
            )
        ).one()
        if recent_count >= VERIFICATION_REQUESTS_PER_HOUR:
            raise HTTPException(
                status_code=429,
                detail="Doğrulama isteği sınırı doldu; daha sonra tekrar deneyin.",
            )

        challenge = VerificationChallenge(
            user_id=user.id,
            channel=channel,
            secret_hash=hash_verification_secret(secret),
            status="delivering",
            expires_at=expires_at,
        )
        session.add(challenge)
        try:
            # The commit is the quota reservation. Provider delivery is never
            # attempted unless this transaction succeeds.
            session.commit()
            session.refresh(challenge)
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=503,
                detail="Doğrulama isteği güvenli biçimde kaydedilemedi.",
            ) from exc
        return challenge


def _finish_verification_delivery(
    session: Session,
    challenge_id,
    user_id,
    channel: str,
    *,
    delivered: bool,
) -> None:
    """Promote a delivered challenge without shadowing a working older code."""

    with serialized_quota(session, f"verification:{user_id}:{channel}"):
        if session.get_bind().dialect.name == "sqlite":
            session.rollback()
        session.expire_all()
        challenge = session.get(VerificationChallenge, challenge_id)
        if challenge is None or challenge.status != "delivering":
            return
        if not delivered:
            challenge.status = "delivery_failed"
            session.add(challenge)
            session.commit()
            return

        # A newer request that already finished must remain authoritative even
        # if this older provider call returns later.
        pending = session.exec(
            select(VerificationChallenge).where(
                VerificationChallenge.user_id == challenge.user_id,
                VerificationChallenge.channel == challenge.channel,
                VerificationChallenge.status == "pending",
            )
        ).all()
        newer_pending = any(
            item.created_at > challenge.created_at for item in pending
        )
        if newer_pending:
            challenge.status = "superseded"
        else:
            for previous in pending:
                previous.status = "superseded"
                session.add(previous)
            challenge.status = "pending"
        session.add(challenge)
        session.commit()


def request_verification(
    session: Session,
    user: UserAccount,
    channel: str,
) -> VerificationDispatchRead:
    if channel == "email" and user.email_verified_at is not None:
        raise HTTPException(status_code=409, detail="E-posta zaten doğrulanmış.")
    if channel == "phone":
        if user.phone_number is None:
            raise HTTPException(status_code=409, detail="Hesapta telefon numarası yok.")
        if user.phone_verified_at is not None:
            raise HTTPException(status_code=409, detail="Telefon zaten doğrulanmış.")
    if channel not in {"email", "phone"}:
        raise HTTPException(status_code=400, detail="Geçersiz doğrulama kanalı.")

    if channel == "email":
        secret = secrets.token_urlsafe(32)
        expires_at = _now() + timedelta(minutes=30)
        message = "E-posta doğrulama bağlantısı gönderildi."
        destination = user.email
    else:
        secret = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = _now() + timedelta(minutes=10)
        message = "Telefon doğrulama kodu gönderildi."
        destination = user.phone_number

    challenge = _reserve_verification_challenge(
        session, user, channel, secret, expires_at
    )

    try:
        development_secret = deliver_verification(channel, destination, secret)
    except HTTPException:
        _finish_verification_delivery(
            session,
            challenge.id,
            user.id,
            channel,
            delivered=False,
        )
        raise

    _finish_verification_delivery(
        session,
        challenge.id,
        user.id,
        channel,
        delivered=True,
    )
    return VerificationDispatchRead(
        channel=channel,
        expires_at=expires_at,
        message=message,
        development_secret=development_secret,
    )


def _activate_free_plan_if_eligible(session: Session, user: UserAccount) -> bool:
    if (
        user.email_verified_at is None
        or user.phone_verified_at is None
        or user.phone_number is None
    ):
        return False

    phone_hash = hash_phone_claim(user.phone_number)
    existing_claim = session.exec(
        select(FreeTrialClaim).where(FreeTrialClaim.phone_hash == phone_hash)
    ).first()
    if existing_claim is not None:
        return False

    pending_subscriptions = session.exec(
        select(BusinessSubscription)
        .join(Business, Business.id == BusinessSubscription.business_id)
        .where(
            Business.admin_user_id == user.id,
            BusinessSubscription.plan_code == "free",
            BusinessSubscription.status == "pending_verification",
        )
        .order_by(Business.created_at)
    ).all()
    pending_subscription = next(
        (
            subscription
            for subscription in pending_subscriptions
            if subscription_is_current(subscription, {"pending_verification"})
        ),
        None,
    )
    if pending_subscription is None:
        return False

    pending_subscription.status = "active"
    pending_subscription.updated_at = _now()
    session.add(pending_subscription)
    session.add(
        FreeTrialClaim(
            phone_hash=phone_hash,
            business_id=pending_subscription.business_id,
            claimed_by_user_id=user.id,
        )
    )
    return True


def confirm_verification(
    session: Session,
    user: UserAccount,
    channel: str,
    secret: str,
) -> VerificationStatusRead:
    if channel not in {"email", "phone"}:
        raise HTTPException(status_code=400, detail="Geçersiz doğrulama kanalı.")
    user_id = user.id

    # E-mail and phone confirmations must be serialized together for one user.
    # Otherwise parallel bad OTPs can overwrite each other's failed-attempt
    # increment, while parallel successful channel confirmations can both miss
    # the transition that activates the free plan.
    with serialized_quota(session, f"verification-confirm-user:{user_id}"):
        if session.get_bind().dialect.name == "sqlite":
            # The process lock is already held. End the dependency's earlier
            # read transaction so this critical section observes the latest
            # committed state in threaded local/test requests.
            session.rollback()
        session.expire_all()
        fresh_user = session.exec(
            select(UserAccount).where(UserAccount.id == user_id)
        ).first()
        if fresh_user is None or not fresh_user.is_active:
            raise HTTPException(status_code=401, detail="Hesap artık etkin değil.")

        challenge = session.exec(
            select(VerificationChallenge)
            .where(
                VerificationChallenge.user_id == user_id,
                VerificationChallenge.channel == channel,
                VerificationChallenge.status == "pending",
            )
            .order_by(VerificationChallenge.created_at.desc())
        ).first()
        if challenge is None:
            raise HTTPException(status_code=404, detail="Bekleyen doğrulama bulunamadı.")

        expires_at = challenge.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= _now():
            challenge.status = "expired"
            session.add(challenge)
            session.commit()
            raise HTTPException(status_code=410, detail="Doğrulama kodunun süresi dolmuş.")

        matches = hmac.compare_digest(
            challenge.secret_hash,
            hash_verification_secret(secret),
        )
        if not matches:
            challenge.failed_attempts += 1
            if challenge.failed_attempts >= VERIFICATION_MAX_ATTEMPTS:
                challenge.status = "locked"
            session.add(challenge)
            session.commit()
            raise HTTPException(status_code=400, detail="Doğrulama kodu hatalı.")

        verified_at = _now()
        if channel == "phone":
            if fresh_user.phone_number is None:
                raise HTTPException(status_code=409, detail="Hesapta telefon numarası yok.")
            phone_hash = hash_phone_identity(fresh_user.phone_number)
            identity = session.exec(
                select(VerifiedPhoneIdentity).where(
                    VerifiedPhoneIdentity.phone_hash == phone_hash
                )
            ).first()
            if identity is not None and identity.user_id != fresh_user.id:
                challenge.status = "conflict"
                session.add(challenge)
                session.commit()
                raise HTTPException(
                    status_code=409,
                    detail="Bu telefon numarası başka bir hesap tarafından doğrulanmış.",
                )
            if identity is None:
                session.add(
                    VerifiedPhoneIdentity(
                        phone_hash=phone_hash,
                        user_id=fresh_user.id,
                        verified_at=verified_at,
                    )
                )
                try:
                    # The unique phone_hash and user_id constraints make the claim
                    # atomic under confirmations from different accounts.
                    session.flush()
                except IntegrityError as exc:
                    session.rollback()
                    persisted_challenge = session.get(
                        VerificationChallenge, challenge.id
                    )
                    if persisted_challenge is not None:
                        persisted_challenge.status = "conflict"
                        session.add(persisted_challenge)
                        session.commit()
                    raise HTTPException(
                        status_code=409,
                        detail="Telefon doğrulama sahipliği aynı anda başka bir hesapça alındı.",
                    ) from exc

        challenge.status = "used"
        challenge.used_at = verified_at
        if channel == "email":
            fresh_user.email_verified_at = verified_at
        else:
            fresh_user.phone_verified_at = verified_at
        session.add(challenge)
        session.add(fresh_user)
        _activate_free_plan_if_eligible(session, fresh_user)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Doğrulama sahipliği başka bir işlem tarafından alındı.",
            ) from exc
        session.refresh(fresh_user)
        return _verification_status(session, fresh_user)
