"""Authentication and active-workspace dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from .database import get_session
from .models import BusinessMembership, UserAccount
from .schemas import MembershipRole
from .security import decode_access_token
from .subscription_service import current_subscription

SessionDep = Annotated[Session, Depends(get_session)]
bearer_scheme = HTTPBearer(auto_error=True)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    session: SessionDep,
) -> UserAccount:
    user_id = decode_access_token(credentials.credentials)
    user = session.get(UserAccount, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Geçersiz veya süresi dolmuş oturum.")
    return user


CurrentUserDep = Annotated[UserAccount, Depends(get_current_user)]


@dataclass(frozen=True)
class WorkspaceContext:
    business_id: UUID
    user_id: UUID
    role: MembershipRole


def get_current_workspace(
    session: SessionDep,
    user: CurrentUserDep,
    x_business_id: Annotated[UUID | None, Header(alias="X-Business-ID")] = None,
) -> WorkspaceContext:
    statement = select(BusinessMembership).where(
        BusinessMembership.user_id == user.id,
        BusinessMembership.is_active.is_(True),
    )
    memberships = list(session.exec(statement).all())
    if not memberships:
        raise HTTPException(
            status_code=403,
            detail="Bu hesap henüz bir işletme çalışma alanına bağlı değil.",
        )

    if x_business_id is None:
        if len(memberships) > 1:
            raise HTTPException(
                status_code=400,
                detail="Birden fazla çalışma alanı var; X-Business-ID seçilmelidir.",
            )
        membership = memberships[0]
    else:
        membership = next(
            (item for item in memberships if item.business_id == x_business_id),
            None,
        )
        if membership is None:
            raise HTTPException(
                status_code=403,
                detail="Seçilen çalışma alanına erişim yetkiniz yok.",
            )

    return WorkspaceContext(
        business_id=membership.business_id,
        user_id=user.id,
        role=MembershipRole(membership.role),
    )


WorkspaceDep = Annotated[WorkspaceContext, Depends(get_current_workspace)]


def require_editor(context: WorkspaceContext) -> None:
    if context.role not in {MembershipRole.ADMIN, MembershipRole.EDITOR}:
        raise HTTPException(status_code=403, detail="Düzenleme yetkisi gerekli.")


def require_admin(context: WorkspaceContext) -> None:
    if context.role is not MembershipRole.ADMIN:
        raise HTTPException(status_code=403, detail="Yönetici yetkisi gerekli.")


def require_ai_access(
    context: WorkspaceContext,
    user: UserAccount,
    session: Session,
) -> None:
    """Guard future campaign and image-analysis endpoints."""

    if user.email_verified_at is None:
        raise HTTPException(
            status_code=403,
            detail="Yapay zekâ özellikleri için e-posta doğrulaması gerekli.",
        )
    subscription = current_subscription(session, context.business_id, {"active"})
    if subscription is None:
        raise HTTPException(
            status_code=403,
            detail="Ücretsiz haklar için işletme yöneticisinin e-posta ve telefonu doğrulanmalıdır.",
        )
