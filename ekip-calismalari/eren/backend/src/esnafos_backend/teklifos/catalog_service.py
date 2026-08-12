"""Tenant-scoped service catalog CRUD and deterministic demo seeds."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from pydantic import ValidationError
from sqlmodel import Session, select

from ..models import ActivityLog, BusinessMembership
from ..workspace_transactions import workspace_write_lock
from .errors import TeklifosError
from .models import ServiceCatalogItem
from .schemas import ServiceCatalogCreate, ServiceCatalogUpdate

DEFAULT_CATALOG_ITEMS: tuple[dict[str, object], ...] = (
    {
        "device_type": "SMARTPHONE",
        "brand": "Apple",
        "model": "iPhone 11",
        "fault_category": "SCREEN_DAMAGE",
        "service_name": "iPhone 11 ekran değişimi",
        "minimum_price": "2200.00",
        "maximum_price": "3600.00",
        "minimum_duration_minutes": 60,
        "maximum_duration_minutes": 120,
        "required_part": "Uyumlu ekran modülü",
    },
    {
        "device_type": "SMARTPHONE",
        "brand": "Apple",
        "model": None,
        "fault_category": "SCREEN_DAMAGE",
        "service_name": "Apple telefon ekran değişimi",
        "minimum_price": "1800.00",
        "maximum_price": "4200.00",
        "minimum_duration_minutes": 60,
        "maximum_duration_minutes": 150,
        "required_part": "Modele uygun ekran modülü",
    },
    {
        "device_type": "SMARTPHONE",
        "brand": None,
        "model": None,
        "fault_category": "SCREEN_DAMAGE",
        "service_name": "Akıllı telefon ekran değişimi",
        "minimum_price": "1200.00",
        "maximum_price": "3500.00",
        "minimum_duration_minutes": 60,
        "maximum_duration_minutes": 150,
        "required_part": "Uyumlu ekran modülü",
    },
    {
        "device_type": "SMARTPHONE",
        "brand": None,
        "model": None,
        "fault_category": "BATTERY_ISSUE",
        "service_name": "Akıllı telefon batarya değişimi",
        "minimum_price": "900.00",
        "maximum_price": "2200.00",
        "minimum_duration_minutes": 45,
        "maximum_duration_minutes": 90,
        "required_part": "Uyumlu batarya",
    },
    {
        "device_type": "LAPTOP",
        "brand": None,
        "model": None,
        "fault_category": "SCREEN_DAMAGE",
        "service_name": "Dizüstü bilgisayar ekran değişimi",
        "minimum_price": "2500.00",
        "maximum_price": "6500.00",
        "minimum_duration_minutes": 120,
        "maximum_duration_minutes": 240,
        "required_part": "Uyumlu ekran paneli",
    },
    {
        "device_type": None,
        "brand": None,
        "model": None,
        "fault_category": "SOFTWARE_ISSUE",
        "service_name": "Genel yazılım inceleme ve düzeltme",
        "minimum_price": "500.00",
        "maximum_price": "1500.00",
        "minimum_duration_minutes": 45,
        "maximum_duration_minutes": 120,
        "required_part": None,
    },
    {
        "device_type": None,
        "brand": None,
        "model": None,
        "fault_category": "LIQUID_CONTACT",
        "service_name": "Sıvı teması incelemesi",
        "minimum_price": "800.00",
        "maximum_price": "4000.00",
        "minimum_duration_minutes": 120,
        "maximum_duration_minutes": 360,
        "required_part": None,
    },
)


def _normalized(value: str | None) -> str | None:
    return value.strip().casefold() if value and value.strip() else None


def _same_scope(
    item: ServiceCatalogItem,
    payload: ServiceCatalogCreate,
) -> bool:
    device_type = payload.device_type.value if payload.device_type is not None else None
    return (
        item.device_type == device_type
        and _normalized(item.brand) == _normalized(payload.brand)
        and _normalized(item.model) == _normalized(payload.model)
        and item.fault_category == payload.fault_category.value
    )


def _require_fresh_admin(session: Session, business_id: UUID, user_id: UUID) -> None:
    membership = session.exec(
        select(BusinessMembership).where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.user_id == user_id,
            BusinessMembership.is_active.is_(True),
            BusinessMembership.role == "admin",
        )
    ).first()
    if membership is None:
        raise TeklifosError(
            403,
            "ADMIN_PERMISSION_REQUIRED",
            "Hizmet kataloğunu yalnız işletme yöneticisi değiştirebilir.",
        )


def list_catalog(
    session: Session,
    business_id: UUID,
    *,
    include_inactive: bool,
) -> list[ServiceCatalogItem]:
    statement = select(ServiceCatalogItem).where(
        ServiceCatalogItem.business_id == business_id
    )
    if not include_inactive:
        statement = statement.where(ServiceCatalogItem.is_active.is_(True))
    return list(
        session.exec(
            statement.order_by(
                ServiceCatalogItem.fault_category,
                ServiceCatalogItem.device_type,
                ServiceCatalogItem.brand,
                ServiceCatalogItem.model,
            )
        ).all()
    )


def read_catalog_item(
    session: Session,
    business_id: UUID,
    item_id: UUID,
) -> ServiceCatalogItem:
    item = session.exec(
        select(ServiceCatalogItem).where(
            ServiceCatalogItem.id == item_id,
            ServiceCatalogItem.business_id == business_id,
        )
    ).first()
    if item is None:
        raise TeklifosError(404, "CATALOG_ITEM_NOT_FOUND", "Katalog kaydı bulunamadı.")
    return item


def _ensure_unique_scope(
    session: Session,
    business_id: UUID,
    payload: ServiceCatalogCreate,
    *,
    excluding_id: UUID | None = None,
) -> None:
    duplicate = next(
        (
            item
            for item in list_catalog(session, business_id, include_inactive=True)
            if item.id != excluding_id and _same_scope(item, payload)
        ),
        None,
    )
    if duplicate is not None:
        raise TeklifosError(
            409,
            "CATALOG_SCOPE_CONFLICT",
            "Aynı cihaz, marka, model ve arıza kapsamında bir katalog kaydı zaten var.",
        )


def create_catalog_item(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    payload: ServiceCatalogCreate,
) -> ServiceCatalogItem:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        _require_fresh_admin(session, business_id, user_id)
        _ensure_unique_scope(session, business_id, payload)
        item = ServiceCatalogItem.model_validate(
            payload,
            update={"business_id": business_id},
        )
        session.add(item)
        session.flush()
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.catalog.created",
                entity_type="service_catalog_item",
                entity_id=item.id,
                details={"fault_category": item.fault_category},
            )
        )
        session.commit()
        session.refresh(item)
        return item


def update_catalog_item(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    item_id: UUID,
    payload: ServiceCatalogUpdate,
) -> ServiceCatalogItem:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        _require_fresh_admin(session, business_id, user_id)
        item = read_catalog_item(session, business_id, item_id)
        merged = {
            "device_type": item.device_type,
            "brand": item.brand,
            "model": item.model,
            "fault_category": item.fault_category,
            "service_name": item.service_name,
            "minimum_price": item.minimum_price,
            "maximum_price": item.maximum_price,
            "minimum_duration_minutes": item.minimum_duration_minutes,
            "maximum_duration_minutes": item.maximum_duration_minutes,
            "required_part": item.required_part,
            "is_active": item.is_active,
        }
        merged.update(payload.model_dump(exclude_unset=True))
        try:
            validated = ServiceCatalogCreate.model_validate(merged)
        except ValidationError as exc:
            raise TeklifosError(
                422,
                "CATALOG_VALIDATION_ERROR",
                "Katalog değişiklikleri birbiriyle uyumlu değil.",
            ) from exc
        _ensure_unique_scope(
            session,
            business_id,
            validated,
            excluding_id=item.id,
        )
        item.sqlmodel_update(validated.model_dump(mode="json"))
        item.updated_at = datetime.now(timezone.utc)
        session.add(item)
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.catalog.updated",
                entity_type="service_catalog_item",
                entity_id=item.id,
                details={"changed_fields": sorted(payload.model_fields_set)},
            )
        )
        session.commit()
        session.refresh(item)
        return item


def deactivate_catalog_item(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    item_id: UUID,
) -> None:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        _require_fresh_admin(session, business_id, user_id)
        item = read_catalog_item(session, business_id, item_id)
        item.is_active = False
        item.updated_at = datetime.now(timezone.utc)
        session.add(item)
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.catalog.deactivated",
                entity_type="service_catalog_item",
                entity_id=item.id,
                details={},
            )
        )
        session.commit()


def seed_default_catalog(
    session: Session,
    business_id: UUID,
    user_id: UUID,
) -> list[ServiceCatalogItem]:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        _require_fresh_admin(session, business_id, user_id)
        existing = list_catalog(session, business_id, include_inactive=True)
        added = 0
        for definition in DEFAULT_CATALOG_ITEMS:
            payload = ServiceCatalogCreate.model_validate(definition)
            if any(_same_scope(item, payload) for item in existing):
                continue
            item = ServiceCatalogItem.model_validate(
                payload,
                update={"business_id": business_id},
            )
            session.add(item)
            session.flush()
            existing.append(item)
            added += 1
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.catalog.seeded",
                entity_type="business",
                entity_id=business_id,
                details={"added_count": added},
            )
        )
        session.commit()
        return list_catalog(session, business_id, include_inactive=False)
