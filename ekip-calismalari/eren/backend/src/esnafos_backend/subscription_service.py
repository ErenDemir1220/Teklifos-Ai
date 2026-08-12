"""Shared subscription validity checks.

Subscription status alone is not sufficient: a provider may leave a row marked
``active`` briefly after its paid period has ended.  Keeping the time check in
one place prevents plan-protected endpoints from drifting apart.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Session, select

from .models import BusinessSubscription


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def subscription_is_current(
    subscription: BusinessSubscription,
    allowed_statuses: Collection[str],
    *,
    now: datetime | None = None,
) -> bool:
    """Return whether a subscription has an allowed status and unexpired period."""

    if subscription.status not in allowed_statuses:
        return False
    current_time = now or datetime.now(timezone.utc)
    if _as_utc(subscription.period_started_at) > current_time:
        return False
    if subscription.period_ends_at is None:
        return True
    return _as_utc(subscription.period_ends_at) > current_time


def current_subscription(
    session: Session,
    business_id: UUID,
    allowed_statuses: Collection[str],
    *,
    now: datetime | None = None,
) -> BusinessSubscription | None:
    """Load the workspace subscription and reject an expired period."""

    subscription = session.exec(
        select(BusinessSubscription).where(
            BusinessSubscription.business_id == business_id
        )
    ).first()
    if subscription is None or not subscription_is_current(
        subscription, allowed_statuses, now=now
    ):
        return None
    return subscription
