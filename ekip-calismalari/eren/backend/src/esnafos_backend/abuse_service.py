"""Pseudonymous throttling and risk-based CAPTCHA decisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address, ip_network
from uuid import UUID

from fastapi import HTTPException, Request
from sqlalchemy import delete, func
from sqlmodel import Session, select

from .captcha_service import verify_captcha
from .config import (
    CAPTCHA_MODE,
    LOGIN_ACCOUNT_HARD_LIMIT,
    LOGIN_IP_HARD_LIMIT,
    LOGIN_RATE_LIMIT_WINDOW_MINUTES,
    REGISTRATION_DEVICE_CAPTCHA_THRESHOLD,
    REGISTRATION_DEVICE_HARD_LIMIT,
    REGISTRATION_IP_CAPTCHA_THRESHOLD,
    REGISTRATION_IP_HARD_LIMIT,
    TRUST_PROXY_HEADERS,
    TRUSTED_PROXY_IPS,
)
from .models import RegistrationAttempt
from .security import hash_abuse_signal, serialized_quota

_REGISTRATION_COUNTED_OUTCOMES = (
    "started",
    "registered",
    "disposable_email",
    "duplicate_email",
    "duplicate_phone",
    "invalid_phone",
    "registration_conflict",
    "captcha_rejected",
)
_RATE_LIMIT_AUDIT_BUCKET = timedelta(hours=1)
_ATTEMPT_RETENTION = timedelta(days=30)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def request_remote_ip(request: Request) -> str:
    """Resolve the configured client IP signal without persisting its raw value."""

    direct_ip = request.client.host if request.client else "unknown"
    if not TRUST_PROXY_HEADERS:
        return direct_ip
    try:
        parsed_direct_ip = ip_address(direct_ip)
        trusted_networks = tuple(
            ip_network(network, strict=False) for network in TRUSTED_PROXY_IPS
        )
    except ValueError:
        return direct_ip

    def is_trusted_proxy(candidate: object) -> bool:
        return any(candidate in network for network in trusted_networks)

    if not is_trusted_proxy(parsed_direct_ip):
        return direct_ip

    # Walk the X-Forwarded-For chain from the application back toward the
    # original client. A conforming proxy appends the address it observed, so
    # attacker-controlled values prepended on the left are never selected while
    # a closer untrusted hop exists. CF-Connecting-IP is deliberately ignored:
    # a generic trusted load balancer may pass a client-supplied copy through.
    forwarded_parts = [
        item.strip()
        for header in request.headers.getlist("x-forwarded-for")
        for item in header.split(",")
    ]
    if not forwarded_parts or any(not item for item in forwarded_parts):
        return str(parsed_direct_ip)
    try:
        forwarded_chain = tuple(ip_address(item) for item in forwarded_parts)
    except ValueError:
        return str(parsed_direct_ip)

    complete_chain = forwarded_chain + (parsed_direct_ip,)
    for candidate in reversed(complete_chain):
        if not is_trusted_proxy(candidate):
            return str(candidate)

    # A valid chain must eventually reach a non-proxy client. If every supplied
    # address is allowlisted, fail closed to the directly connected peer rather
    # than selecting a value the caller may have prepended.
    return str(parsed_direct_ip)


def _new_attempt(
    session: Session,
    ip_hash: str,
    device_hash: str,
    outcome: str,
) -> RegistrationAttempt:
    attempt = RegistrationAttempt(
        ip_hash=ip_hash,
        device_hash=device_hash,
        outcome=outcome,
    )
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


def _record_rate_limited_attempt(
    session: Session,
    ip_hash: str,
    device_hash: str,
) -> RegistrationAttempt:
    """Keep one audit marker per signal pair and hour, not one per rejected hit."""

    recent = session.exec(
        select(RegistrationAttempt)
        .where(
            RegistrationAttempt.ip_hash == ip_hash,
            RegistrationAttempt.device_hash == device_hash,
            RegistrationAttempt.outcome == "rate_limited",
            RegistrationAttempt.created_at >= _now() - _RATE_LIMIT_AUDIT_BUCKET,
        )
        .order_by(RegistrationAttempt.created_at.desc())
    ).first()
    if recent is not None:
        return recent
    return _new_attempt(session, ip_hash, device_hash, "rate_limited")


def prune_expired_registration_attempts(
    session: Session,
    *,
    now: datetime | None = None,
) -> int:
    """Delete pseudonymous abuse signals after the fixed 30-day policy window."""

    result = session.exec(
        delete(RegistrationAttempt).where(
            RegistrationAttempt.created_at < (now or _now()) - _ATTEMPT_RETENTION
        )
    )
    session.commit()
    return int(result.rowcount or 0)


def _registration_counts(
    session: Session,
    ip_hash: str,
    device_hash: str,
    has_device_id: bool,
) -> tuple[int, int]:
    now = _now()
    ip_count = session.exec(
        select(func.count()).select_from(RegistrationAttempt).where(
            RegistrationAttempt.ip_hash == ip_hash,
            RegistrationAttempt.outcome.in_(_REGISTRATION_COUNTED_OUTCOMES),
            RegistrationAttempt.created_at >= now - timedelta(hours=1),
        )
    ).one()
    device_count = 0
    if has_device_id:
        device_count = session.exec(
            select(func.count()).select_from(RegistrationAttempt).where(
                RegistrationAttempt.device_hash == device_hash,
                RegistrationAttempt.outcome.in_(_REGISTRATION_COUNTED_OUTCOMES),
                RegistrationAttempt.created_at >= now - timedelta(days=1),
            )
        ).one()
    return ip_count, device_count


def _registration_hard_limit_reached(
    ip_count: int,
    device_count: int,
    has_device_id: bool,
) -> bool:
    return ip_count >= REGISTRATION_IP_HARD_LIMIT or (
        has_device_id and device_count >= REGISTRATION_DEVICE_HARD_LIMIT
    )


def _registration_lock_signals(
    ip_hash: str, device_hash: str, has_device_id: bool
) -> tuple[str, ...]:
    signals = [f"registration-ip:{ip_hash}"]
    if has_device_id:
        signals.append(f"registration-device:{device_hash}")
    return tuple(signals)


def guard_registration(
    session: Session,
    request: Request,
    device_id: str | None,
    captcha_token: str | None,
) -> RegistrationAttempt:
    """Apply registration limits and return an auditable in-progress attempt.

    A bare 428 CAPTCHA prompt is deliberately not persisted as an attempt.  The
    same request can therefore be retried with a valid token without consuming
    the final hard-limit slot. Invalid CAPTCHA submissions are still counted.
    """

    remote_ip = request_remote_ip(request)
    user_agent = request.headers.get("user-agent", "unknown")[:512]
    normalized_device_id = device_id.strip()[:200] if device_id else ""
    has_device_id = bool(normalized_device_id)
    device_signal = (
        normalized_device_id
        if has_device_id
        else f"missing:{remote_ip}:{user_agent}"
    )
    ip_hash = hash_abuse_signal("ip", remote_ip)
    device_hash = hash_abuse_signal("device", device_signal)

    lock_signals = _registration_lock_signals(
        ip_hash, device_hash, has_device_id
    )
    with serialized_quota(session, *lock_signals):
        ip_count, device_count = _registration_counts(
            session, ip_hash, device_hash, has_device_id
        )
        if _registration_hard_limit_reached(
            ip_count, device_count, has_device_id
        ):
            _record_rate_limited_attempt(session, ip_hash, device_hash)
            raise HTTPException(
                status_code=429,
                detail="Bu ağ veya cihaz için kayıt sınırı doldu; daha sonra tekrar deneyin.",
            )

        captcha_required = (
            ip_count >= REGISTRATION_IP_CAPTCHA_THRESHOLD
            or (
                has_device_id
                and device_count >= REGISTRATION_DEVICE_CAPTCHA_THRESHOLD
            )
        )
        if not captcha_required and CAPTCHA_MODE != "always":
            return _new_attempt(session, ip_hash, device_hash, "started")

    # Never hold a database/process quota lock while waiting for Turnstile.
    # PostgreSQL advisory locks are transaction-scoped, so end the read-only
    # decision transaction before the external network call.
    session.rollback()
    try:
        verify_captcha(captcha_token, remote_ip, captcha_required)
    except HTTPException as exc:
        # Only a rejected client token consumes an attempt. A missing token can
        # be retried, and a provider outage must not lock a legitimate device.
        if exc.status_code == 400:
            with serialized_quota(session, *lock_signals):
                _new_attempt(session, ip_hash, device_hash, "captcha_rejected")
        raise

    # Re-check capacity after the external call. Only this committed reservation
    # authorizes the registration route to create an account.
    with serialized_quota(session, *lock_signals):
        ip_count, device_count = _registration_counts(
            session, ip_hash, device_hash, has_device_id
        )
        if _registration_hard_limit_reached(
            ip_count, device_count, has_device_id
        ):
            _record_rate_limited_attempt(session, ip_hash, device_hash)
            raise HTTPException(
                status_code=429,
                detail="Bu ağ veya cihaz için kayıt sınırı doldu; daha sonra tekrar deneyin.",
            )
        return _new_attempt(session, ip_hash, device_hash, "started")


@dataclass(frozen=True)
class LoginSignals:
    ip_hash: str
    account_ip_hash: str
    attempt_id: UUID


def guard_login(session: Session, request: Request, normalized_email: str) -> LoginSignals:
    """Reject excessive password checks before invoking the expensive hash."""

    remote_ip = request_remote_ip(request)
    ip_hash = hash_abuse_signal("login-ip", remote_ip)
    # A global account hard lock lets anyone who knows an e-mail address deny
    # the real owner access. Keep the tighter bucket scoped to account + IP;
    # the separate IP bucket still limits broad credential-stuffing attempts.
    account_ip_hash = hash_abuse_signal(
        "login-account-ip", f"{normalized_email}:{remote_ip}"
    )
    with serialized_quota(
        session,
        f"login-ip:{ip_hash}",
        f"login-account-ip:{account_ip_hash}",
    ):
        cutoff = _now() - timedelta(minutes=LOGIN_RATE_LIMIT_WINDOW_MINUTES)
        latest_success = session.exec(
            select(RegistrationAttempt)
            .where(
                RegistrationAttempt.device_hash == account_ip_hash,
                RegistrationAttempt.outcome == "login_succeeded",
                RegistrationAttempt.created_at >= cutoff,
            )
            .order_by(RegistrationAttempt.created_at.desc())
        ).first()
        account_cutoff = latest_success.created_at if latest_success else cutoff
        counted_outcomes = ("login_failed", "login_pending")

        ip_failures = session.exec(
            select(func.count()).select_from(RegistrationAttempt).where(
                RegistrationAttempt.ip_hash == ip_hash,
                RegistrationAttempt.outcome.in_(counted_outcomes),
                RegistrationAttempt.created_at >= cutoff,
            )
        ).one()
        account_failures = session.exec(
            select(func.count()).select_from(RegistrationAttempt).where(
                RegistrationAttempt.device_hash == account_ip_hash,
                RegistrationAttempt.outcome.in_(counted_outcomes),
                RegistrationAttempt.created_at >= account_cutoff,
            )
        ).one()
        if (
            ip_failures >= LOGIN_IP_HARD_LIMIT
            or account_failures >= LOGIN_ACCOUNT_HARD_LIMIT
        ):
            _new_attempt(
                session,
                ip_hash,
                account_ip_hash,
                "login_rate_limited",
            )
            raise HTTPException(
                status_code=429,
                detail="Çok fazla başarısız giriş denemesi; daha sonra tekrar deneyin.",
                headers={"Retry-After": str(LOGIN_RATE_LIMIT_WINDOW_MINUTES * 60)},
            )
        attempt = _new_attempt(session, ip_hash, account_ip_hash, "login_pending")
        return LoginSignals(
            ip_hash=ip_hash,
            account_ip_hash=account_ip_hash,
            attempt_id=attempt.id,
        )


def record_login_result(
    session: Session,
    signals: LoginSignals,
    *,
    succeeded: bool,
) -> None:
    attempt = session.get(RegistrationAttempt, signals.attempt_id)
    if attempt is None or attempt.outcome != "login_pending":
        raise HTTPException(
            status_code=503,
            detail="Giriş denemesi güvenli biçimde sonuçlandırılamadı.",
        )
    attempt.outcome = "login_succeeded" if succeeded else "login_failed"
    session.add(attempt)
    session.commit()
