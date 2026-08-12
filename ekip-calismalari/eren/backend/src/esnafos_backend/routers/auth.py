"""Public registration, login, and current-account endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ..abuse_service import guard_login, guard_registration, record_login_result
from ..account_service import (
    build_account_read,
    find_user_by_email,
    is_disposable_email,
    normalize_email,
    release_expired_unverified_account,
)
from ..delivery import validate_phone_destination
from ..dependencies import CurrentUserDep, SessionDep
from ..models import (
    ActivityLog,
    Business,
    BusinessMembership,
    BusinessSubscription,
    UserAccount,
    VerifiedPhoneIdentity,
)
from ..schemas import (
    AccountRead,
    LoginRequest,
    MembershipRole,
    RegistrationType,
    TokenResponse,
    UserRegistration,
)
from ..security import (
    create_access_token,
    hash_password,
    hash_phone_identity,
    verify_password_for_user,
)

router = APIRouter(prefix="/api/v1", tags=["authentication"])


@router.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: UserRegistration,
    session: SessionDep,
    request: Request,
    device_id: Annotated[str | None, Header(alias="X-Device-ID")] = None,
) -> TokenResponse:
    attempt = guard_registration(
        session=session,
        request=request,
        device_id=device_id,
        captcha_token=payload.captcha_token,
    )
    email = normalize_email(str(payload.email))
    if is_disposable_email(email):
        attempt.outcome = "disposable_email"
        session.add(attempt)
        session.commit()
        raise HTTPException(
            status_code=422,
            detail="Geçici e-posta adresleriyle kayıt olunamaz.",
        )
    existing_user = find_user_by_email(session, email)
    if (
        existing_user is not None
        and not release_expired_unverified_account(session, existing_user)
    ):
        attempt.outcome = "duplicate_email"
        session.add(attempt)
        session.commit()
        raise HTTPException(status_code=409, detail="Bu e-posta zaten kayıtlı.")
    if payload.phone_number is not None:
        try:
            validate_phone_destination(payload.phone_number)
        except HTTPException:
            attempt.outcome = "invalid_phone"
            session.add(attempt)
            session.commit()
            raise
        phone_owner = session.exec(
            select(VerifiedPhoneIdentity).where(
                VerifiedPhoneIdentity.phone_hash
                == hash_phone_identity(payload.phone_number)
            )
        ).first()
        if phone_owner is not None:
            attempt.outcome = "duplicate_phone"
            session.add(attempt)
            session.commit()
            raise HTTPException(
                status_code=409,
                detail="Bu telefon numarası başka bir hesapta kayıtlı.",
            )

    try:
        user = UserAccount(
            email=email,
            display_name=payload.display_name.strip(),
            phone_number=payload.phone_number,
            password_hash=hash_password(payload.password),
        )
        session.add(user)
        session.flush()

        if payload.registration_type is RegistrationType.BUSINESS:
            business = Business(
                name=payload.business_name.strip(),  # type: ignore[union-attr]
                sector=payload.business_sector.strip(),  # type: ignore[union-attr]
                city=payload.business_city.strip(),  # type: ignore[union-attr]
                admin_user_id=user.id,
            )
            session.add(business)
            session.flush()
            session.add(
                BusinessMembership(
                    business_id=business.id,
                    user_id=user.id,
                    role=MembershipRole.ADMIN.value,
                )
            )
            session.add(
                BusinessSubscription(
                    business_id=business.id,
                    plan_code="free",
                    status="pending_verification",
                )
            )
            session.add(
                ActivityLog(
                    business_id=business.id,
                    actor_user_id=user.id,
                    action="business.created",
                    entity_type="business",
                    entity_id=business.id,
                )
            )
        elif payload.registration_type is RegistrationType.CUSTOMER:
            from ..teklifos.models import Customer
            customer_profile = Customer(
                user_id=user.id,
                full_name=payload.display_name.strip(),
                phone=payload.phone_number,
                city="",
                district=""
            )
            session.add(customer_profile)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        persisted_attempt = session.get(type(attempt), attempt.id)
        if persisted_attempt is not None:
            persisted_attempt.outcome = "registration_conflict"
            session.add(persisted_attempt)
            session.commit()
        raise HTTPException(status_code=409, detail="Kayıt oluşturulamadı.") from exc
    session.refresh(user)
    attempt.outcome = "registered"
    session.add(attempt)
    session.commit()
    return TokenResponse(
        access_token=create_access_token(user.id),
        account=build_account_read(session, user),
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: SessionDep, request: Request) -> TokenResponse:
    email = normalize_email(str(payload.email))
    login_signals = guard_login(session, request, email)
    user = find_user_by_email(session, email)
    password_matches = verify_password_for_user(
        payload.password,
        user.password_hash if user is not None else None,
    )
    if user is None or not password_matches:
        record_login_result(session, login_signals, succeeded=False)
        raise HTTPException(status_code=401, detail="E-posta veya şifre hatalı.")
    if not user.is_active:
        record_login_result(session, login_signals, succeeded=False)
        raise HTTPException(status_code=403, detail="Hesap erişime kapalı.")
    record_login_result(session, login_signals, succeeded=True)
    return TokenResponse(
        access_token=create_access_token(user.id),
        account=build_account_read(session, user),
    )


@router.get("/account/me", response_model=AccountRead, tags=["account"])
def read_current_account(user: CurrentUserDep, session: SessionDep) -> AccountRead:
    return build_account_read(session, user)
