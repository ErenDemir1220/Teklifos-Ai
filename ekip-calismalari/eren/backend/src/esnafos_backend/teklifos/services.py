"""Transactional TEKLİFOS customer and service-request use cases."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from hashlib import sha256
from typing import TypeVar
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel

from ..models import ActivityLog
from ..security import hash_durable_signal
from ..workspace_transactions import workspace_write_lock
from .errors import TeklifosError
from .models import Customer, ServiceRequest, TeklifosIdempotencyRecord
from .permissions import require_fresh_write_role
from .repositories import (
    get_customer,
    get_idempotency_record,
    get_service_request,
    get_service_request_by_public_token,
    list_customers,
    list_service_requests,
)
from .schemas import (
    CustomerCreate,
    CustomerRead,
    CustomerUpdate,
    ServiceRequestCreate,
    ServiceRequestRead,
    ServiceRequestUpdate,
)
from .status_service import record_initial_status

ReadModel = TypeVar("ReadModel", CustomerRead, ServiceRequestRead)


def _fingerprint(payload: SQLModel) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _key_hash(
    operation: str, business_id: UUID, user_id: UUID, key: str
) -> str:
    return hash_durable_signal(
        f"teklifos-{operation}-idempotency",
        f"{business_id}:{user_id}:{key}",
    )


def _replay(
    record: TeklifosIdempotencyRecord,
    fingerprint: str,
    response_type: type[ReadModel],
) -> ReadModel:
    if record.request_fingerprint != fingerprint:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_KEY_CONFLICT",
            "Idempotency-Key farklı bir istek için daha önce kullanılmış.",
        )
    try:
        return response_type.model_validate(record.response_snapshot)
    except (TypeError, ValidationError) as exc:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_REPLAY_FAILED",
            "Önceki işlem sonucu güvenli biçimde tekrar oynatılamıyor.",
        ) from exc


def _activity(
    business_id: UUID,
    user_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID,
    details: dict[str, object] | None = None,
) -> ActivityLog:
    return ActivityLog(
        business_id=business_id,
        actor_user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )


def create_customer(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    payload: CustomerCreate,
    idempotency_key: str,
) -> tuple[CustomerRead, bool]:
    operation = "customer.create"
    fingerprint = _fingerprint(payload)
    key_hash = _key_hash(operation, business_id, user_id, idempotency_key)
    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
            require_fresh_write_role(session, business_id, user_id)
            stored = get_idempotency_record(
                session, business_id, user_id, operation, key_hash
            )
            if stored is not None:
                return _replay(stored, fingerprint, CustomerRead), True

            customer = Customer.model_validate(
                payload,
                update={"business_id": business_id},
            )
            session.add(customer)
            session.flush()
            snapshot = CustomerRead.model_validate(customer)
            session.add(
                TeklifosIdempotencyRecord(
                    business_id=business_id,
                    actor_user_id=user_id,
                    operation=operation,
                    idempotency_key_hash=key_hash,
                    request_fingerprint=fingerprint,
                    resource_type="customer",
                    resource_id=customer.id,
                    response_snapshot=snapshot.model_dump(mode="json"),
                )
            )
            session.add(
                _activity(
                    business_id,
                    user_id,
                    "teklifos.customer.created",
                    "customer",
                    customer.id,
                )
            )
            session.commit()
            return snapshot, False
    except IntegrityError as exc:
        session.rollback()
        stored = get_idempotency_record(
            session, business_id, user_id, operation, key_hash
        )
        if stored is not None:
            return _replay(stored, fingerprint, CustomerRead), True
        raise TeklifosError(
            409,
            "CUSTOMER_CREATE_CONFLICT",
            "Müşteri eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc


def read_customer(session: Session, business_id: UUID, customer_id: UUID) -> Customer:
    customer = get_customer(session, business_id, customer_id)
    if customer is None:
        raise TeklifosError(404, "CUSTOMER_NOT_FOUND", "Müşteri bulunamadı.")
    return customer


def read_customers(
    session: Session, business_id: UUID, limit: int, offset: int
) -> list[Customer]:
    return list_customers(session, business_id, limit, offset)


def update_customer(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    customer_id: UUID,
    payload: CustomerUpdate,
) -> Customer:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        require_fresh_write_role(session, business_id, user_id)
        customer = read_customer(session, business_id, customer_id)
        customer.sqlmodel_update(payload.model_dump(exclude_unset=True))
        customer.updated_at = datetime.now(timezone.utc)
        session.add(customer)
        session.add(
            _activity(
                business_id,
                user_id,
                "teklifos.customer.updated",
                "customer",
                customer.id,
                {"changed_fields": sorted(payload.model_fields_set)},
            )
        )
        session.commit()
        session.refresh(customer)
        return customer


def create_service_request(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    payload: ServiceRequestCreate,
    idempotency_key: str,
) -> tuple[ServiceRequestRead, bool]:
    operation = "service_request.create"
    fingerprint = _fingerprint(payload)
    key_hash = _key_hash(operation, business_id, user_id, idempotency_key)
    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
            require_fresh_write_role(session, business_id, user_id)
            stored = get_idempotency_record(
                session, business_id, user_id, operation, key_hash
            )
            if stored is not None:
                return _replay(stored, fingerprint, ServiceRequestRead), True
            if get_customer(session, business_id, payload.customer_id) is None:
                raise TeklifosError(
                    404,
                    "CUSTOMER_NOT_FOUND",
                    "Servis talebinin bağlanacağı müşteri bulunamadı.",
                )

            request = ServiceRequest.model_validate(
                payload,
                update={
                    "business_id": business_id,
                    "tracking_code": f"TS-{uuid4().hex[:12].upper()}",
                },
            )
            session.add(request)
            session.flush()
            record_initial_status(session, request, user_id)
            snapshot = ServiceRequestRead.model_validate(request)
            session.add(
                TeklifosIdempotencyRecord(
                    business_id=business_id,
                    actor_user_id=user_id,
                    operation=operation,
                    idempotency_key_hash=key_hash,
                    request_fingerprint=fingerprint,
                    resource_type="service_request",
                    resource_id=request.id,
                    response_snapshot=snapshot.model_dump(mode="json"),
                )
            )
            session.add(
                _activity(
                    business_id,
                    user_id,
                    "teklifos.service_request.created",
                    "service_request",
                    request.id,
                    {
                        "customer_id": str(request.customer_id),
                        "device_type": request.device_type,
                        "fault_category": request.fault_category,
                        "status": request.status,
                    },
                )
            )
            session.commit()
            return snapshot, False
    except IntegrityError as exc:
        session.rollback()
        stored = get_idempotency_record(
            session, business_id, user_id, operation, key_hash
        )
        if stored is not None:
            return _replay(stored, fingerprint, ServiceRequestRead), True
        raise TeklifosError(
            409,
            "SERVICE_REQUEST_CREATE_CONFLICT",
            "Servis talebi eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc


def read_service_request(
    session: Session, business_id: UUID, request_id: UUID
) -> ServiceRequest:
    request = get_service_request(session, business_id, request_id)
    if request is None:
        raise TeklifosError(
            404, "SERVICE_REQUEST_NOT_FOUND", "Servis talebi bulunamadı."
        )
    return request


def read_service_request_by_public_token(
    session: Session, business_id: UUID, public_token: UUID
) -> ServiceRequest:
    request = get_service_request_by_public_token(session, business_id, public_token)
    if request is None:
        raise TeklifosError(
            404, "SERVICE_REQUEST_NOT_FOUND", "Servis talebi bulunamadı."
        )
    return request


def read_service_requests(
    session: Session, business_id: UUID, limit: int, offset: int
) -> list[ServiceRequest]:
    return list_service_requests(session, business_id, limit, offset)


def update_service_request(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    request_id: UUID,
    payload: ServiceRequestUpdate,
) -> ServiceRequest:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        require_fresh_write_role(session, business_id, user_id)
        request = read_service_request(session, business_id, request_id)
        changes = payload.model_dump(exclude_unset=True)
        try:
            candidate = ServiceRequestCreate.model_validate(
                {
                    "customer_id": request.customer_id,
                    "device_type": changes.get("device_type", request.device_type),
                    "brand": changes.get("brand", request.brand),
                    "model": changes.get("model", request.model),
                    "serial_number": changes.get(
                        "serial_number", request.serial_number
                    ),
                    "fault_category": changes.get(
                        "fault_category", request.fault_category
                    ),
                    "customer_description": changes.get(
                        "customer_description", request.customer_description
                    ),
                    "device_operational": changes.get(
                        "device_operational", request.device_operational
                    ),
                    "touchscreen_operational": changes.get(
                        "touchscreen_operational", request.touchscreen_operational
                    ),
                    "charging_operational": changes.get(
                        "charging_operational", request.charging_operational
                    ),
                    "data_loss_risk": changes.get(
                        "data_loss_risk", request.data_loss_risk
                    ),
                    "liquid_contact": changes.get(
                        "liquid_contact", request.liquid_contact
                    ),
                    "battery_swelling": changes.get(
                        "battery_swelling", request.battery_swelling
                    ),
                    "overheating": changes.get("overheating", request.overheating),
                    "burning_smell": changes.get(
                        "burning_smell", request.burning_smell
                    ),
                    "electrical_hazard": changes.get(
                        "electrical_hazard", request.electrical_hazard
                    ),
                    "damage_visible_by_user": changes.get(
                        "damage_visible_by_user", request.damage_visible_by_user
                    ),
                    "preferred_date": changes.get(
                        "preferred_date", request.preferred_date
                    ),
                    "preferred_time": changes.get(
                        "preferred_time", request.preferred_time
                    ),
                    "urgent_requested": changes.get(
                        "urgent_requested", request.urgent_requested
                    ),
                }
            )
        except ValidationError as exc:
            raise TeklifosError(
                422,
                "VALIDATION_ERROR",
                "Değişiklikler servis talebinin mevcut alanlarıyla uyumlu değil.",
                {
                    "fields": [
                        {
                            "field": ".".join(str(item) for item in error["loc"]),
                            "message": error["msg"],
                            "type": error["type"],
                        }
                        for error in exc.errors()
                    ]
                },
            ) from exc
        request.sqlmodel_update(candidate.model_dump(exclude={"customer_id"}))
        request.updated_at = datetime.now(timezone.utc)
        session.add(request)
        session.add(
            _activity(
                business_id,
                user_id,
                "teklifos.service_request.updated",
                "service_request",
                request.id,
                {"changed_fields": sorted(payload.model_fields_set)},
            )
        )
        session.commit()
        session.refresh(request)
        return request
