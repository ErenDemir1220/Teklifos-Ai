"""Fresh workspace role checks shared by TEKLIFOS write services."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, select

from ..models import BusinessMembership
from ..schemas import MembershipRole
from .errors import TeklifosError

WRITE_ROLES = {MembershipRole.ADMIN.value, MembershipRole.EDITOR.value}


def require_fresh_write_role(
    session: Session, business_id: UUID, user_id: UUID
) -> BusinessMembership:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.user_id == user_id,
            BusinessMembership.is_active.is_(True),
        )
    ).first()
    if membership is None or membership.role not in WRITE_ROLES:
        raise TeklifosError(
            403,
            "WRITE_PERMISSION_REQUIRED",
            "Bu işlem için yönetici veya servis çalışanı yetkisi gereklidir.",
        )
    return membership
