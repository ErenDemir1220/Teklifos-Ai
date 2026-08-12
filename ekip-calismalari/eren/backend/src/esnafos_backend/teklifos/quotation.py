"""Editable quotation generation that never mutates automatic estimations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models import ActivityLog
from ..security import hash_durable_signal
from ..workspace_transactions import workspace_write_lock
from .catalog_service import read_catalog_item
from .errors import TeklifosError
from .models import Estimation, Quotation, ServiceRequest, TeklifosIdempotencyRecord
from .permissions import require_fresh_write_role
from .repositories import get_idempotency_record
from .schemas import QuotationRead, QuotationUpdate
from .services import read_customer, read_service_request
from .status_service import apply_status_transition

FAULT_LABELS = {
    "SCREEN_DAMAGE": "ekran hasarı",
    "TOUCHSCREEN_FAILURE": "dokunmatik arızası",
    "BATTERY_ISSUE": "batarya sorunu",
    "CHARGING_PORT_OR_ADAPTER": "şarj sorunu",
    "CAMERA_ISSUE": "kamera sorunu",
    "SPEAKER_OR_MICROPHONE": "ses bileşeni sorunu",
    "LIQUID_CONTACT": "sıvı teması",
    "SOFTWARE_ISSUE": "yazılım sorunu",
    "DEVICE_NOT_POWERING_ON": "açılmama sorunu",
    "OVERHEATING": "aşırı ısınma",
    "SLOW_PERFORMANCE": "performans sorunu",
    "DISK_FAILURE": "disk sorunu",
    "RAM_ISSUE": "bellek sorunu",
    "KEYBOARD_OR_TOUCHPAD": "klavye veya touchpad sorunu",
    "SOFTWARE_INSTALLATION": "yazılım kurulumu",
    "OTHER": "bildirilen arıza",
}


def _quotation_key_hash(business_id: UUID, user_id: UUID, key: str) -> str:
    return hash_durable_signal(
        "teklifos-quotation-idempotency",
        f"{business_id}:{user_id}:{key}",
    )


def _fingerprint(estimation_id: UUID) -> str:
    return sha256(
        json.dumps(
            {"estimation_id": str(estimation_id)},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _owned_estimation(
    session: Session,
    business_id: UUID,
    request_id: UUID,
    estimation_id: UUID,
) -> Estimation:
    estimation = session.exec(
        select(Estimation).where(
            Estimation.id == estimation_id,
            Estimation.business_id == business_id,
            Estimation.service_request_id == request_id,
        )
    ).first()
    if estimation is None:
        raise TeklifosError(404, "ESTIMATION_NOT_FOUND", "Analiz kaydı bulunamadı.")
    return estimation


def _midpoint_price(estimation: Estimation) -> Decimal | None:
    if estimation.minimum_price is None or estimation.maximum_price is None:
        return None
    return ((estimation.minimum_price + estimation.maximum_price) / 2).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def _default_duration(estimation: Estimation) -> int | None:
    if (
        estimation.minimum_duration_minutes is None
        or estimation.maximum_duration_minutes is None
    ):
        return None
    return round(
        (estimation.minimum_duration_minutes + estimation.maximum_duration_minutes)
        / 2
    )


def _format_price(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def build_quotation_message(
    *,
    customer_name: str,
    request: ServiceRequest,
    estimation: Estimation,
    service_name: str | None,
    quoted_price: Decimal | None,
    quoted_duration_minutes: int | None,
) -> str:
    device_name = " ".join(
        value for value in (request.brand, request.model) if value
    ) or ("akıllı telefon" if request.device_type == "SMARTPHONE" else "dizüstü bilgisayar")
    assessment_name = service_name or FAULT_LABELS.get(
        request.fault_category,
        "bildirilen arıza",
    )
    paragraphs = [
        f"Merhaba {customer_name},",
        (
            f"{device_name} cihazınız için {assessment_name} kapsamında "
            "ön değerlendirme tamamlandı."
        ),
    ]
    if quoted_price is not None:
        paragraphs.append(f"Ön teklif tutarı {_format_price(quoted_price)} TL'dir.")
    if quoted_duration_minutes is not None:
        paragraphs.append(
            f"Tahmini servis süresi {quoted_duration_minutes} dakikadır."
        )
    if estimation.photo_sufficient is False:
        paragraphs.append(
            "Fotoğraf teknik olarak yetersiz olduğu için daha net ve aydınlık yeni bir fotoğraf rica ediyoruz."
        )
    if estimation.safety_level != "low":
        paragraphs.extend(estimation.warnings)
    if request.preferred_date is None:
        paragraphs.append("Henüz kesin bir randevu oluşturulmamıştır.")
    else:
        preferred = request.preferred_date.strftime("%d.%m.%Y")
        if request.preferred_time is not None:
            preferred += f" {request.preferred_time.strftime('%H:%M')}"
        paragraphs.append(
            f"Belirttiğiniz {preferred} tercihi kesin randevu değildir; ayrıca onaylanacaktır."
        )
    paragraphs.append(
        "Bu metin kesin arıza teşhisi değildir; nihai kapsam ve ücret fiziksel inceleme sonrasında netleşir."
    )
    return "\n\n".join(dict.fromkeys(paragraphs))


def _replay_quotation(
    record: TeklifosIdempotencyRecord,
    fingerprint: str,
) -> QuotationRead:
    if record.request_fingerprint != fingerprint:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_KEY_CONFLICT",
            "Idempotency-Key farklı bir teklif için daha önce kullanılmış.",
        )
    try:
        return QuotationRead.model_validate(record.response_snapshot)
    except (TypeError, ValidationError) as exc:
        raise TeklifosError(
            409,
            "IDEMPOTENCY_REPLAY_FAILED",
            "Önceki teklif sonucu güvenli biçimde tekrar oynatılamıyor.",
        ) from exc


def create_quotation(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    request_id: UUID,
    estimation_id: UUID,
    idempotency_key: str,
) -> tuple[QuotationRead, bool]:
    operation = "quotation.create"
    fingerprint = _fingerprint(estimation_id)
    key_hash = _quotation_key_hash(business_id, user_id, idempotency_key)
    try:
        with workspace_write_lock(session, business_id) as business:
            if business is None:
                raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
            require_fresh_write_role(session, business_id, user_id)
            request = read_service_request(session, business_id, request_id)
            estimation = _owned_estimation(
                session,
                business_id,
                request.id,
                estimation_id,
            )
            stored = get_idempotency_record(
                session,
                business_id,
                user_id,
                operation,
                key_hash,
            )
            if stored is not None:
                return _replay_quotation(stored, fingerprint), True
            existing = session.exec(
                select(Quotation).where(Quotation.estimation_id == estimation.id)
            ).first()
            if existing is not None:
                return QuotationRead.model_validate(existing), True

            customer = read_customer(session, business_id, request.customer_id)
            catalog_item = (
                read_catalog_item(session, business_id, estimation.catalog_item_id)
                if estimation.catalog_item_id is not None
                else None
            )
            quoted_price = _midpoint_price(estimation)
            quoted_duration = _default_duration(estimation)
            quotation = Quotation(
                business_id=business_id,
                service_request_id=request.id,
                estimation_id=estimation.id,
                created_by_user_id=user_id,
                updated_by_user_id=user_id,
                quotation_number=f"TKL-{datetime.now(timezone.utc).year}-{uuid4().hex[:8].upper()}",
                quoted_price=quoted_price,
                quoted_duration_minutes=quoted_duration,
                message=build_quotation_message(
                    customer_name=customer.full_name,
                    request=request,
                    estimation=estimation,
                    service_name=(
                        catalog_item.service_name if catalog_item is not None else None
                    ),
                    quoted_price=quoted_price,
                    quoted_duration_minutes=quoted_duration,
                ),
            )
            session.add(quotation)
            session.flush()
            if request.status == "ANALYZED":
                apply_status_transition(
                    session,
                    request,
                    user_id,
                    "QUOTATION_CREATED",
                    "Teklif taslağı oluşturuldu.",
                )
            snapshot = QuotationRead.model_validate(quotation)
            session.add(
                TeklifosIdempotencyRecord(
                    business_id=business_id,
                    actor_user_id=user_id,
                    operation=operation,
                    idempotency_key_hash=key_hash,
                    request_fingerprint=fingerprint,
                    resource_type="quotation",
                    resource_id=quotation.id,
                    response_snapshot=snapshot.model_dump(mode="json"),
                )
            )
            session.add(
                ActivityLog(
                    business_id=business_id,
                    actor_user_id=user_id,
                    action="teklifos.quotation.created",
                    entity_type="quotation",
                    entity_id=quotation.id,
                    details={
                        "service_request_id": str(request.id),
                        "estimation_id": str(estimation.id),
                        "has_price": quotation.quoted_price is not None,
                    },
                )
            )
            session.commit()
            return snapshot, False
    except IntegrityError as exc:
        session.rollback()
        stored = get_idempotency_record(
            session,
            business_id,
            user_id,
            operation,
            key_hash,
        )
        if stored is not None:
            return _replay_quotation(stored, fingerprint), True
        raise TeklifosError(
            409,
            "QUOTATION_CREATE_CONFLICT",
            "Teklif eş zamanlı bir işlem nedeniyle oluşturulamadı.",
        ) from exc


def list_quotations(
    session: Session,
    business_id: UUID,
    request_id: UUID,
) -> list[Quotation]:
    read_service_request(session, business_id, request_id)
    return list(
        session.exec(
            select(Quotation)
            .where(
                Quotation.business_id == business_id,
                Quotation.service_request_id == request_id,
            )
            .order_by(Quotation.created_at.desc(), Quotation.id.desc())
        ).all()
    )


def read_quotation(
    session: Session,
    business_id: UUID,
    quotation_id: UUID,
) -> Quotation:
    quotation = session.exec(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.business_id == business_id,
        )
    ).first()
    if quotation is None:
        raise TeklifosError(404, "QUOTATION_NOT_FOUND", "Teklif bulunamadı.")
    return quotation


def update_quotation(
    session: Session,
    business_id: UUID,
    user_id: UUID,
    quotation_id: UUID,
    payload: QuotationUpdate,
) -> Quotation:
    with workspace_write_lock(session, business_id) as business:
        if business is None:
            raise TeklifosError(404, "BUSINESS_NOT_FOUND", "İşletme bulunamadı.")
        require_fresh_write_role(session, business_id, user_id)
        quotation = read_quotation(session, business_id, quotation_id)
        quotation.sqlmodel_update(payload.model_dump(exclude_unset=True))
        quotation.updated_by_user_id = user_id
        quotation.updated_at = datetime.now(timezone.utc)
        session.add(quotation)
        session.add(
            ActivityLog(
                business_id=business_id,
                actor_user_id=user_id,
                action="teklifos.quotation.updated",
                entity_type="quotation",
                entity_id=quotation.id,
                details={"changed_fields": sorted(payload.model_fields_set)},
            )
        )
        session.commit()
        session.refresh(quotation)
        return quotation
