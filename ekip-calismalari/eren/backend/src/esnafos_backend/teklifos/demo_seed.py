"""Idempotent local demo workspace provisioning for TEKLIFOS."""

from __future__ import annotations

from datetime import datetime, timezone
from os import environ
from uuid import UUID

from sqlmodel import Session, select

from ..account_service import find_user_by_email, normalize_email
from ..models import (
    Business,
    BusinessMembership,
    BusinessSubscription,
    UserAccount,
)
from ..schemas import LoginRequest
from ..security import hash_password, verify_password
from ..seed import seed_plans
from .catalog_service import seed_default_catalog
from .estimation_service import create_estimation
from .schemas import CustomerCreate, ServiceRequestCreate
from .services import create_customer, create_service_request

DEMO_EMAIL_ENV = "TEKLIFOS_DEMO_EMAIL"
DEMO_PASSWORD_ENV = "TEKLIFOS_DEMO_PASSWORD"  # Environment variable name; secret-scan: allow
DEFAULT_DEMO_EMAIL = "demo.teklifos@example.com"
DEFAULT_BUSINESS_NAME = "Demo Teknik Servis"


def _required_password() -> str:
    password = environ.get(DEMO_PASSWORD_ENV, "")
    if not 8 <= len(password) <= 128:
        raise RuntimeError(
            f"{DEMO_PASSWORD_ENV} 8-128 karakter arasında tanımlanmalıdır."
        )
    return password


def _ensure_owner(session: Session, email: str, password: str) -> UserAccount:
    user = find_user_by_email(session, email)
    now = datetime.now(timezone.utc)
    if user is not None:
        if not verify_password(password, user.password_hash):
            raise RuntimeError(
                "Demo e-posta adresi farklı bir parolayla kayıtlı; mevcut hesap değiştirilmedi."
            )
        if not user.is_active:
            raise RuntimeError("Demo hesabı erişime kapalı; seed işlemi durduruldu.")
        if user.email_verified_at is None:
            user.email_verified_at = now
            user.updated_at = now
            session.add(user)
            session.commit()
        return user

    user = UserAccount(
        email=email,
        display_name="Demo Servis Yöneticisi",
        password_hash=hash_password(password),
        email_verified_at=now,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _ensure_business(session: Session, owner: UserAccount) -> Business:
    business = session.exec(
        select(Business).where(
            Business.admin_user_id == owner.id,
            Business.name == DEFAULT_BUSINESS_NAME,
        )
    ).first()
    if business is None:
        business = Business(
            name=DEFAULT_BUSINESS_NAME,
            sector="Teknik Servis",
            city="Ankara",
            admin_user_id=owner.id,
        )
        session.add(business)
        session.flush()
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == business.id,
            BusinessMembership.user_id == owner.id,
        )
    ).first()
    if membership is None:
        session.add(
            BusinessMembership(
                business_id=business.id,
                user_id=owner.id,
                role="admin",
            )
        )
    else:
        membership.role = "admin"
        membership.is_active = True
        session.add(membership)

    subscription = session.exec(
        select(BusinessSubscription).where(
            BusinessSubscription.business_id == business.id
        )
    ).first()
    if subscription is None:
        session.add(
            BusinessSubscription(
                business_id=business.id,
                plan_code="free",
                status="active",
            )
        )
    else:
        subscription.status = "active"
        subscription.updated_at = datetime.now(timezone.utc)
        session.add(subscription)
    session.commit()
    session.refresh(business)
    return business


def _seed_request(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    *,
    key: str,
    customer: CustomerCreate,
    request: dict[str, object],
    analyze: bool,
) -> UUID:
    customer_read, _ = create_customer(
        session,
        business_id,
        user_id,
        customer,
        f"teklifos-demo-{key}-customer-v1",
    )
    request_read, _ = create_service_request(
        session,
        business_id,
        user_id,
        ServiceRequestCreate.model_validate(
            {"customer_id": customer_read.id, **request}
        ),
        f"teklifos-demo-{key}-request-v1",
    )
    if analyze:
        create_estimation(
            session,
            business_id,
            user_id,
            request_read.id,
            f"teklifos-demo-{key}-analysis-v1",
        )
    return request_read.id


def seed_demo_workspace(session: Session) -> dict[str, object]:
    """Create the official demo workspace without returning its password."""

    password = _required_password()
    email = normalize_email(environ.get(DEMO_EMAIL_ENV, DEFAULT_DEMO_EMAIL))
    LoginRequest.model_validate({"email": email, "password": password})
    seed_plans(session)
    owner = _ensure_owner(session, email, password)
    business = _ensure_business(session, owner)
    catalog = seed_default_catalog(session, business.id, owner.id)

    common = {
        "device_type": "SMARTPHONE",
        "serial_number": None,
        "device_operational": True,
        "touchscreen_operational": True,
        "charging_operational": True,
        "data_loss_risk": False,
        "liquid_contact": False,
        "battery_swelling": False,
        "overheating": False,
        "burning_smell": False,
        "electrical_hazard": False,
        "damage_visible_by_user": True,
        "preferred_date": None,
        "preferred_time": None,
        "urgent_requested": False,
    }
    request_ids = [
        _seed_request(
            session,
            business.id,
            owner.id,
            key="normal-iphone11",
            customer=CustomerCreate(
                full_name="Ayşe Kaya",
                phone="+905550000101",
                email=None,
                notes="Ekran hasarı için servis kaydı.",
            ),
            request={
                **common,
                "brand": "Apple",
                "model": "iPhone 11",
                "fault_category": "SCREEN_DAMAGE",
                "customer_description": "Telefon düştükten sonra ekran görüntü vermiyor.",
                "touchscreen_operational": False,
            },
            analyze=False,
        ),
        _seed_request(
            session,
            business.id,
            owner.id,
            key="battery-swelling",
            customer=CustomerCreate(
                full_name="Can Aydın",
                phone="+905550000102",
                email=None,
                notes="Batarya şişmesi ve performans düşüşü bildirimi.",
            ),
            request={
                **common,
                "brand": "Samsung",
                "model": "Galaxy S21",
                "fault_category": "BATTERY_ISSUE",
                "customer_description": "Batarya çok hızlı tükeniyor ve arka kapakta şişme fark edildi.",
                "battery_swelling": True,
                "urgent_requested": True,
            },
            analyze=True,
        ),
        _seed_request(
            session,
            business.id,
            owner.id,
            key="catalog-missing",
            customer=CustomerCreate(
                full_name="Deniz Arslan",
                phone="+905550000103",
                email=None,
                notes="Dizüstü bilgisayar güç ve şarj kontrolü.",
            ),
            request={
                **common,
                "device_type": "LAPTOP",
                "brand": "Apple",
                "model": "MacBook Air M1",
                "fault_category": "OTHER",
                "customer_description": "Cihaz şarj olmuyor ve adaptör takılıyken açılmıyor.",
                "damage_visible_by_user": False,
            },
            analyze=True,
        ),
    ]
    return {
        "email": email,
        "business_id": str(business.id),
        "business_name": business.name,
        "catalog_item_count": len(catalog),
        "service_request_ids": [str(item) for item in request_ids],
    }
