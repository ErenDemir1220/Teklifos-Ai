"""Account and workspace response helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from .config import DISPOSABLE_EMAIL_DOMAINS, PENDING_ACCOUNT_EXPIRY_HOURS
from .models import (
    Business,
    BusinessMembership,
    BusinessSubscription,
    UserAccount,
    VerificationChallenge,
)
from .schemas import AccountRead, MembershipRole, WorkspaceRead
from .subscription_service import subscription_is_current


def normalize_email(email: str) -> str:
    return email.strip().lower()


def is_disposable_email(email: str) -> bool:
    """Check an operator-maintained deny list, including subdomains."""

    domain = normalize_email(email).rsplit("@", 1)[-1]
    return any(
        domain == blocked or domain.endswith("." + blocked)
        for blocked in DISPOSABLE_EMAIL_DOMAINS
    )


def find_user_by_email(session: Session, email: str) -> UserAccount | None:
    statement = select(UserAccount).where(
        UserAccount.email == normalize_email(email)
    )
    return session.exec(statement).first()


def release_expired_unverified_account(
    session: Session,
    user: UserAccount,
    *,
    now: datetime | None = None,
) -> bool:
    """Release an abandoned, never-verified e-mail without deleting audit data.

    We deliberately tombstone rather than cascade-delete.  Existing workspaces
    and activity remain auditable, while the inactive account can no longer use
    its old tokens and the real owner can register the e-mail address again.
    """

    if user.email_verified_at is not None or user.phone_verified_at is not None:
        return False
    current_time = now or datetime.now(timezone.utc)
    created_at = user.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if created_at > current_time - timedelta(hours=PENDING_ACCOUNT_EXPIRY_HOURS):
        return False

    user.email = f"expired-{user.id.hex}@invalid.esnafos.local"
    user.phone_number = None
    user.is_active = False
    user.updated_at = current_time
    session.add(user)

    challenges = session.exec(
        select(VerificationChallenge).where(
            VerificationChallenge.user_id == user.id,
            VerificationChallenge.status.in_(("pending", "delivering")),
        )
    ).all()
    for challenge in challenges:
        challenge.status = "expired"
        session.add(challenge)

    pending_subscriptions = session.exec(
        select(BusinessSubscription)
        .join(Business, Business.id == BusinessSubscription.business_id)
        .where(
            Business.admin_user_id == user.id,
            BusinessSubscription.status == "pending_verification",
        )
    ).all()
    for subscription in pending_subscriptions:
        subscription.status = "expired"
        subscription.updated_at = current_time
        session.add(subscription)

    session.commit()
    return True


def build_account_read(session: Session, user: UserAccount) -> AccountRead:
    statement = select(BusinessMembership).where(
        BusinessMembership.user_id == user.id,
        BusinessMembership.is_active.is_(True),
    )
    memberships = session.exec(statement).all()
    workspaces: list[WorkspaceRead] = []
    for membership in memberships:
        business = session.get(Business, membership.business_id)
        subscription_statement = select(BusinessSubscription).where(
            BusinessSubscription.business_id == membership.business_id
        )
        subscription = session.exec(subscription_statement).first()
        if business is None or subscription is None:
            continue
        workspaces.append(
            WorkspaceRead(
                id=business.id,
                name=business.name,
                role=MembershipRole(membership.role),
                plan_code=subscription.plan_code,
                subscription_status=(
                    subscription.status
                    if subscription_is_current(
                        subscription, {subscription.status}
                    )
                    else "expired"
                ),
            )
        )
    return AccountRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified=user.email_verified_at is not None,
        phone_verified=user.phone_verified_at is not None,
        workspaces=workspaces,
    )
