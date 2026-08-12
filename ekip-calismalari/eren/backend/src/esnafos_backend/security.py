"""Password hashing and JWT helpers."""

from __future__ import annotations

import base64
import hmac
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from threading import RLock
from uuid import UUID

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import text
from sqlmodel import Session

from .config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    IDENTITY_HMAC_KEY,
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
)

password_hash = PasswordHash.recommended()
# Unknown accounts still perform one real password verification.  This reduces
# e-mail enumeration through response timing without storing a fake user.
_DUMMY_PASSWORD_HASH = password_hash.hash("not-a-real-account-password")
_PROCESS_QUOTA_LOCK = RLock()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    return password_hash.verify(password, encoded_hash)


def verify_password_for_user(
    password: str, encoded_hash: str | None
) -> bool:
    """Verify against a real hash or a fixed dummy hash in constant workflow."""

    return verify_password(password, encoded_hash or _DUMMY_PASSWORD_HASH)


def create_access_token(user_id: UUID) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> UUID | None:
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        subject = payload.get("sub")
        return UUID(subject) if isinstance(subject, str) else None
    except (InvalidTokenError, ValueError):
        return None


def hash_verification_secret(secret: str) -> str:
    return hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        secret.encode("utf-8"),
        sha256,
    ).hexdigest()


def hash_phone_claim(phone_number: str) -> str:
    return hmac.new(
        IDENTITY_HMAC_KEY.encode("utf-8"),
        ("free-trial:" + phone_number).encode("utf-8"),
        sha256,
    ).hexdigest()


def hash_phone_identity(phone_number: str) -> str:
    """Pseudonymous stable key for exclusive verified phone ownership."""

    return hmac.new(
        IDENTITY_HMAC_KEY.encode("utf-8"),
        ("verified-phone:" + phone_number).encode("utf-8"),
        sha256,
    ).hexdigest()


def hash_abuse_signal(kind: str, value: str) -> str:
    """Store network/device signals without retaining their raw values."""

    return hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        f"abuse:{kind}:{value}".encode(),
        sha256,
    ).hexdigest()


def hash_durable_signal(kind: str, value: str) -> str:
    """Hash retry/idempotency signals with the stable identity key."""

    return hmac.new(
        IDENTITY_HMAC_KEY.encode("utf-8"),
        f"durable:{kind}:{value}".encode(),
        sha256,
    ).hexdigest()


def derive_team_invitation_token(
    business_id: UUID,
    actor_user_id: UUID,
    idempotency_key: str,
) -> str:
    """Derive a replayable high-entropy invite token without storing plaintext."""

    digest = hmac.new(
        IDENTITY_HMAC_KEY.encode("utf-8"),
        (
            f"team-invitation:v1:{business_id}:{actor_user_id}:"
            f"{idempotency_key}"
        ).encode(),
        sha256,
    ).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _advisory_lock_key(signal: str) -> int:
    unsigned = int.from_bytes(sha256(signal.encode("utf-8")).digest()[:8], "big")
    return unsigned - (1 << 64) if unsigned >= (1 << 63) else unsigned


@contextmanager
def serialized_quota(session: Session, *signals: str) -> Iterator[None]:
    """Serialize a quota decision until its reservation is committed.

    PostgreSQL transaction advisory locks coordinate every API instance. SQLite
    is a local-development database, so one process-wide re-entrant lock is
    sufficient and also keeps threaded TestClient requests deterministic.
    """

    bind = session.get_bind()
    if bind.dialect.name == "postgresql":
        for lock_key in sorted({_advisory_lock_key(item) for item in signals}):
            session.exec(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                params={"lock_key": lock_key},
            )
        yield
        return

    with _PROCESS_QUOTA_LOCK:
        yield
