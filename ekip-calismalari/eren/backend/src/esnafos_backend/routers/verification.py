"""Email and phone verification endpoints."""

from fastapi import APIRouter

from ..dependencies import CurrentUserDep, SessionDep
from ..schemas import (
    VerificationConfirm,
    VerificationDispatchRead,
    VerificationStatusRead,
)
from ..verification_service import confirm_verification, request_verification

router = APIRouter(prefix="/api/v1/auth/verification", tags=["verification"])


@router.post("/email/request", response_model=VerificationDispatchRead)
def request_email_verification(
    session: SessionDep, user: CurrentUserDep
) -> VerificationDispatchRead:
    return request_verification(session, user, "email")


@router.post("/email/confirm", response_model=VerificationStatusRead)
def confirm_email_verification(
    payload: VerificationConfirm,
    session: SessionDep,
    user: CurrentUserDep,
) -> VerificationStatusRead:
    return confirm_verification(session, user, "email", payload.secret)


@router.post("/phone/request", response_model=VerificationDispatchRead)
def request_phone_verification(
    session: SessionDep, user: CurrentUserDep
) -> VerificationDispatchRead:
    return request_verification(session, user, "phone")


@router.post("/phone/confirm", response_model=VerificationStatusRead)
def confirm_phone_verification(
    payload: VerificationConfirm,
    session: SessionDep,
    user: CurrentUserDep,
) -> VerificationStatusRead:
    return confirm_verification(session, user, "phone", payload.secret)
