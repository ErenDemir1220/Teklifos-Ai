"""Workspace team invitations, roles, access removal, and admin transfer."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ..account_service import find_user_by_email, normalize_email
from ..config import PUBLIC_WEB_URL
from ..dependencies import (
    CurrentUserDep,
    SessionDep,
    WorkspaceDep,
    require_admin,
)
from ..models import (
    ActivityLog,
    BusinessMembership,
    PlanDefinition,
    TeamInvitation,
    UserAccount,
)
from ..schemas import (
    ActivityRead,
    AdminTransferRequest,
    InvitationRole,
    MembershipRole,
    TeamInvitationAccept,
    TeamInvitationCreate,
    TeamInvitationCreated,
    TeamInvitationRead,
    TeamMemberRead,
    TeamMemberRoleUpdate,
)
from ..security import derive_team_invitation_token
from ..subscription_service import current_subscription
from ..workspace_transactions import workspace_write_lock

router = APIRouter(prefix="/api/v1", tags=["team"])
OptionalIdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
]


def _created_invitation(
    invitation: TeamInvitation,
    raw_token: str,
) -> TeamInvitationCreated:
    return TeamInvitationCreated(
        id=invitation.id,
        email=invitation.email,
        role=InvitationRole(invitation.role),
        expires_at=invitation.expires_at,
        invite_token=raw_token,
        invite_link=f"{PUBLIC_WEB_URL}/invite/{quote(raw_token, safe='')}",
    )


def _require_fresh_admin(
    business_id: UUID, user_id: UUID, session: SessionDep
) -> BusinessMembership:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.user_id == user_id,
            BusinessMembership.role == MembershipRole.ADMIN.value,
            BusinessMembership.is_active.is_(True),
        )
    ).first()
    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="Bu işlem için güncel işletme yöneticisi yetkisi gerekir.",
        )
    return membership


def _active_plan(
    business_id: UUID, session: SessionDep
) -> PlanDefinition:
    subscription = current_subscription(
        session,
        business_id,
        {"active", "pending_verification"},
    )
    plan = (
        session.get(PlanDefinition, subscription.plan_code)
        if subscription is not None
        else None
    )
    if plan is None:
        raise HTTPException(status_code=409, detail="Aktif işletme planı bulunamadı.")
    return plan


def _assert_invitation_capacity(business_id: UUID, session: SessionDep) -> None:
    plan = _active_plan(business_id, session)
    active_count = session.exec(
        select(func.count()).select_from(BusinessMembership).where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.is_active.is_(True),
        )
    ).one()
    pending_count = session.exec(
        select(func.count()).select_from(TeamInvitation).where(
            TeamInvitation.business_id == business_id,
            TeamInvitation.status == "pending",
            TeamInvitation.expires_at > datetime.now(timezone.utc),
        )
    ).one()
    if active_count + pending_count >= plan.team_member_limit:
        raise HTTPException(
            status_code=403,
            detail=f"{plan.name} planının {plan.team_member_limit} kişilik ekip limiti doldu.",
        )


def _record_activity(
    session: SessionDep,
    business_id: UUID,
    actor_user_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID | None,
    details: dict | None = None,
) -> None:
    session.add(
        ActivityLog(
            business_id=business_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
    )


@router.get("/team", response_model=list[TeamMemberRead])
def list_team(session: SessionDep, context: WorkspaceDep) -> list[TeamMemberRead]:
    memberships = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == context.business_id,
            BusinessMembership.is_active.is_(True),
        )
    ).all()
    result: list[TeamMemberRead] = []
    for membership in memberships:
        user = session.get(UserAccount, membership.user_id)
        if user is None:
            continue
        result.append(
            TeamMemberRead(
                user_id=user.id,
                email=user.email,
                display_name=user.display_name,
                role=MembershipRole(membership.role),
                joined_at=membership.joined_at,
            )
        )
    return result


@router.post(
    "/team/invitations",
    response_model=TeamInvitationCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    payload: TeamInvitationCreate,
    session: SessionDep,
    context: WorkspaceDep,
    idempotency_key: OptionalIdempotencyKey = None,
) -> TeamInvitationCreated:
    require_admin(context)
    email = normalize_email(str(payload.email))
    now = datetime.now(timezone.utc)
    raw_token = (
        derive_team_invitation_token(
            context.business_id,
            context.user_id,
            idempotency_key,
        )
        if idempotency_key is not None
        else secrets.token_urlsafe(32)
    )
    token_hash = sha256(raw_token.encode("utf-8")).hexdigest()

    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_admin(context.business_id, context.user_id, session)

            if idempotency_key is not None:
                replay = session.exec(
                    select(TeamInvitation).where(
                        TeamInvitation.token_hash == token_hash,
                    )
                ).first()
                if replay is not None:
                    if (
                        replay.business_id != context.business_id
                        or replay.invited_by_user_id != context.user_id
                        or replay.email != email
                        or replay.role != payload.role.value
                    ):
                        raise HTTPException(
                            status_code=409,
                            detail=(
                                "Idempotency-Key farklı bir ekip daveti "
                                "isteğinde kullanılmış."
                            ),
                        )
                    return _created_invitation(replay, raw_token)

            invited_user = find_user_by_email(session, email)
            if invited_user is not None:
                membership = session.exec(
                    select(BusinessMembership).where(
                        BusinessMembership.business_id == context.business_id,
                        BusinessMembership.user_id == invited_user.id,
                        BusinessMembership.is_active.is_(True),
                    )
                ).first()
                if membership is not None:
                    raise HTTPException(status_code=409, detail="Kullanıcı zaten ekipte.")

            existing = session.exec(
                select(TeamInvitation).where(
                    TeamInvitation.business_id == context.business_id,
                    TeamInvitation.email == email,
                    TeamInvitation.status == "pending",
                )
            ).first()
            if existing is not None:
                expires_at = existing.expires_at
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)
                if expires_at > now:
                    raise HTTPException(
                        status_code=409,
                        detail="Bu e-posta için bekleyen davet var.",
                    )
                existing.status = "expired"
                session.add(existing)
                session.flush()

            _assert_invitation_capacity(context.business_id, session)
            invitation = TeamInvitation(
                business_id=context.business_id,
                invited_by_user_id=context.user_id,
                email=email,
                role=payload.role.value,
                token_hash=token_hash,
                expires_at=now + timedelta(days=7),
            )
            session.add(invitation)
            session.flush()
            _record_activity(
                session,
                context.business_id,
                context.user_id,
                "team.invitation_created",
                "team_invitation",
                invitation.id,
                {"email": email, "role": payload.role.value},
            )
            session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Aynı kişiye eş zamanlı bir davet daha oluşturuldu.",
        ) from exc
    session.refresh(invitation)
    return _created_invitation(invitation, raw_token)


@router.get("/team/invitations", response_model=list[TeamInvitationRead])
def list_pending_invitations(
    session: SessionDep,
    context: WorkspaceDep,
) -> list[TeamInvitation]:
    require_admin(context)
    _require_fresh_admin(context.business_id, context.user_id, session)
    now = datetime.now(timezone.utc)
    statement = (
        select(TeamInvitation)
        .where(
            TeamInvitation.business_id == context.business_id,
            TeamInvitation.status == "pending",
            TeamInvitation.expires_at > now,
        )
        .order_by(TeamInvitation.created_at.desc(), TeamInvitation.id.desc())
    )
    return list(session.exec(statement).all())


@router.delete(
    "/team/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def cancel_invitation(
    invitation_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> None:
    require_admin(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_admin(context.business_id, context.user_id, session)
        invitation = session.exec(
            select(TeamInvitation).where(
                TeamInvitation.id == invitation_id,
                TeamInvitation.business_id == context.business_id,
                TeamInvitation.status == "pending",
            )
        ).first()
        if invitation is None:
            raise HTTPException(status_code=404, detail="Bekleyen davet bulunamadı.")
        expires_at = invitation.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            invitation.status = "expired"
            session.add(invitation)
            session.commit()
            raise HTTPException(status_code=410, detail="Davetin süresi zaten dolmuş.")
        invitation.status = "cancelled"
        session.add(invitation)
        _record_activity(
            session,
            context.business_id,
            context.user_id,
            "team.invitation_cancelled",
            "team_invitation",
            invitation.id,
            {"email": invitation.email, "role": invitation.role},
        )
        session.commit()


@router.post("/team/invitations/accept", response_model=TeamMemberRead)
def accept_invitation(
    payload: TeamInvitationAccept,
    session: SessionDep,
    user: CurrentUserDep,
) -> TeamMemberRead:
    token = payload.token
    token_hash = sha256(token.encode("utf-8")).hexdigest()
    invitation_lookup = session.exec(
        select(TeamInvitation).where(
            TeamInvitation.token_hash == token_hash,
        )
    ).first()
    if invitation_lookup is None:
        raise HTTPException(status_code=404, detail="Davet bulunamadı veya kullanılmış.")
    invitation_id = invitation_lookup.id
    business_id = invitation_lookup.business_id

    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            invitation = session.exec(
                select(TeamInvitation).where(
                    TeamInvitation.id == invitation_id,
                )
            ).first()
            if invitation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Davet bulunamadı veya kullanılmış.",
                )

            if invitation.status == "accepted":
                if normalize_email(user.email) != invitation.email:
                    raise HTTPException(
                        status_code=403,
                        detail="Davet farklı bir e-posta hesabına ait.",
                    )
                membership = session.exec(
                    select(BusinessMembership).where(
                        BusinessMembership.business_id == invitation.business_id,
                        BusinessMembership.user_id == user.id,
                        BusinessMembership.is_active.is_(True),
                    )
                ).first()
                if membership is None:
                    raise HTTPException(
                        status_code=409,
                        detail="Davet daha önce kullanılmış; ekip erişimi artık etkin değil.",
                    )
                return TeamMemberRead(
                    user_id=user.id,
                    email=user.email,
                    display_name=user.display_name,
                    role=MembershipRole(membership.role),
                    joined_at=membership.joined_at,
                )
            if invitation.status != "pending":
                raise HTTPException(
                    status_code=410 if invitation.status == "expired" else 404,
                    detail="Davet artık kullanılamaz.",
                )

            expires_at = invitation.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= datetime.now(timezone.utc):
                invitation.status = "expired"
                session.add(invitation)
                session.commit()
                raise HTTPException(status_code=410, detail="Davetin süresi dolmuş.")
            if normalize_email(user.email) != invitation.email:
                raise HTTPException(
                    status_code=403,
                    detail="Davet farklı bir e-posta hesabına ait.",
                )
            if user.email_verified_at is None:
                raise HTTPException(
                    status_code=403,
                    detail="Ekip davetini kabul etmeden önce e-posta doğrulanmalıdır.",
                )

            plan = _active_plan(invitation.business_id, session)
            active_count = session.exec(
                select(func.count()).select_from(BusinessMembership).where(
                    BusinessMembership.business_id == invitation.business_id,
                    BusinessMembership.is_active.is_(True),
                )
            ).one()
            if active_count >= plan.team_member_limit:
                raise HTTPException(status_code=403, detail="Ekip üye limiti dolmuş.")

            membership = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == invitation.business_id,
                    BusinessMembership.user_id == user.id,
                )
            ).first()
            if membership is None:
                membership = BusinessMembership(
                    business_id=invitation.business_id,
                    user_id=user.id,
                    role=invitation.role,
                )
            else:
                membership.role = invitation.role
                membership.is_active = True
                membership.joined_at = datetime.now(timezone.utc)
            invitation.status = "accepted"
            session.add(membership)
            session.add(invitation)
            _record_activity(
                session,
                invitation.business_id,
                user.id,
                "team.invitation_accepted",
                "user",
                user.id,
                {"role": invitation.role},
            )
            session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Davet başka bir istek tarafından işlendi.",
        ) from exc
    session.refresh(membership)
    return TeamMemberRead(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=MembershipRole(membership.role),
        joined_at=membership.joined_at,
    )


@router.patch("/team/members/{user_id}", response_model=TeamMemberRead)
def update_member_role(
    user_id: UUID,
    payload: TeamMemberRoleUpdate,
    session: SessionDep,
    context: WorkspaceDep,
) -> TeamMemberRead:
    require_admin(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_admin(context.business_id, context.user_id, session)
        membership = session.exec(
            select(BusinessMembership).where(
                BusinessMembership.business_id == context.business_id,
                BusinessMembership.user_id == user_id,
                BusinessMembership.is_active.is_(True),
            )
        ).first()
        if membership is None:
            raise HTTPException(status_code=404, detail="Aktif ekip üyesi bulunamadı.")
        if membership.role == MembershipRole.ADMIN.value:
            raise HTTPException(
                status_code=409,
                detail="Yönetici rolü bu işlemle değiştirilemez; yöneticilik devri kullanılmalıdır.",
            )
        user = session.get(UserAccount, membership.user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Ekip üyesi hesabı bulunamadı.")
        if membership.role != payload.role.value:
            previous_role = membership.role
            membership.role = payload.role.value
            session.add(membership)
            _record_activity(
                session,
                context.business_id,
                context.user_id,
                "team.member_role_updated",
                "user",
                user_id,
                {"previous_role": previous_role, "role": payload.role.value},
            )
            session.commit()
            session.refresh(membership)
    return TeamMemberRead(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=MembershipRole(membership.role),
        joined_at=membership.joined_at,
    )


@router.delete("/team/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    user_id: UUID,
    session: SessionDep,
    context: WorkspaceDep,
) -> None:
    require_admin(context)
    with workspace_write_lock(session, context.business_id) as business:
        if business is None:
            raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
        _require_fresh_admin(context.business_id, context.user_id, session)
        membership = session.exec(
            select(BusinessMembership).where(
                BusinessMembership.business_id == context.business_id,
                BusinessMembership.user_id == user_id,
                BusinessMembership.is_active.is_(True),
            )
        ).first()
        if membership is None:
            raise HTTPException(status_code=404, detail="Aktif ekip üyesi bulunamadı.")
        if membership.role == MembershipRole.ADMIN.value:
            raise HTTPException(
                status_code=409,
                detail="Yönetici kaldırılamaz; önce yöneticilik devredilmelidir.",
            )
        membership.is_active = False
        session.add(membership)
        _record_activity(
            session,
            context.business_id,
            context.user_id,
            "team.member_removed",
            "user",
            user_id,
        )
        session.commit()


@router.post("/team/admin-transfer", response_model=list[TeamMemberRead])
def transfer_admin(
    payload: AdminTransferRequest,
    session: SessionDep,
    context: WorkspaceDep,
) -> list[TeamMemberRead]:
    require_admin(context)
    if payload.new_admin_user_id == context.user_id:
        raise HTTPException(status_code=409, detail="Bu kullanıcı zaten yönetici.")
    try:
        with workspace_write_lock(session, context.business_id) as business:
            if business is None:
                raise HTTPException(status_code=404, detail="İşletme bulunamadı.")
            _require_fresh_admin(context.business_id, context.user_id, session)
            subscription = current_subscription(
                session, context.business_id, {"active"}
            )
            if subscription is None:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Yöneticilik devredilmeden önce işletme hesabının "
                        "doğrulanıp planının etkinleşmesi gerekir."
                    ),
                )

            current = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == context.business_id,
                    BusinessMembership.user_id == context.user_id,
                    BusinessMembership.role == MembershipRole.ADMIN.value,
                    BusinessMembership.is_active.is_(True),
                )
            ).first()
            if current is None:
                raise HTTPException(
                    status_code=409,
                    detail="Yöneticilik başka bir kullanıcıya devredilmiş.",
                )
            target = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == context.business_id,
                    BusinessMembership.user_id == payload.new_admin_user_id,
                    BusinessMembership.is_active.is_(True),
                )
            ).first()
            if target is None:
                raise HTTPException(
                    status_code=404,
                    detail="Yeni yönetici ekipte bulunamadı.",
                )

            # Flush the demotion first so the partial unique index never sees
            # two active admins, even inside a single transaction.
            current.role = MembershipRole.EDITOR.value
            session.add(current)
            session.flush()
            target.role = MembershipRole.ADMIN.value
            business.admin_user_id = target.user_id
            session.add(target)
            session.add(business)
            _record_activity(
                session,
                context.business_id,
                context.user_id,
                "team.admin_transferred",
                "user",
                target.user_id,
            )
            session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Yöneticilik başka bir istek tarafından devredildi.",
        ) from exc
    return list_team(session, context)


@router.get("/activity", response_model=list[ActivityRead], tags=["activity"])
def list_activity(
    session: SessionDep,
    context: WorkspaceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> list[ActivityLog]:
    plan = _active_plan(context.business_id, session)
    statement = select(ActivityLog).where(
        ActivityLog.business_id == context.business_id
    )
    if plan.history_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=plan.history_days)
        statement = statement.where(ActivityLog.created_at >= cutoff)
    statement = (
        statement.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(session.exec(statement).all())
