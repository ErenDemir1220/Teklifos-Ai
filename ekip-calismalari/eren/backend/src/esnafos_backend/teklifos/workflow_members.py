"""Active TEKLIFOS technician lookup shared by scheduling and work orders."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, select

from ..models import BusinessMembership, UserAccount
from .errors import TeklifosError
from .permissions import WRITE_ROLES


def active_technicians(
    session: Session, business_id: UUID
) -> list[tuple[BusinessMembership, UserAccount]]:
    return list(
        session.exec(
            select(BusinessMembership, UserAccount)
            .join(UserAccount, UserAccount.id == BusinessMembership.user_id)
            .where(
                BusinessMembership.business_id == business_id,
                BusinessMembership.is_active.is_(True),
                BusinessMembership.role.in_(WRITE_ROLES),
                UserAccount.is_active.is_(True),
            )
            .order_by(UserAccount.display_name, UserAccount.id)
        ).all()
    )


def require_active_technician(
    session: Session, business_id: UUID, user_id: UUID
) -> tuple[BusinessMembership, UserAccount]:
    technician = next(
        (
            item
            for item in active_technicians(session, business_id)
            if item[0].user_id == user_id
        ),
        None,
    )
    if technician is None:
        raise TeklifosError(
            422,
            "ACTIVE_TECHNICIAN_REQUIRED",
            "Randevu veya iş emri yalnız aktif yönetici ya da servis çalışanına atanabilir.",
        )
    return technician
