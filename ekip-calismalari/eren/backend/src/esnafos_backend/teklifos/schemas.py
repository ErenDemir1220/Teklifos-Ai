"""Validated TEKLİFOS customer and service-request API contracts."""

from __future__ import annotations

import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import ConfigDict, EmailStr, field_validator, model_validator
from sqlmodel import Field, SQLModel

from .domain import DeviceType, FaultCategory, ServiceRequestStatus

PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")

PHONE_FAULT_CATEGORIES = {
    FaultCategory.SCREEN_DAMAGE,
    FaultCategory.TOUCHSCREEN_FAILURE,
    FaultCategory.BATTERY_ISSUE,
    FaultCategory.CHARGING_PORT_OR_ADAPTER,
    FaultCategory.CAMERA_ISSUE,
    FaultCategory.SPEAKER_OR_MICROPHONE,
    FaultCategory.LIQUID_CONTACT,
    FaultCategory.SOFTWARE_ISSUE,
    FaultCategory.DEVICE_NOT_POWERING_ON,
    FaultCategory.OTHER,
}
LAPTOP_FAULT_CATEGORIES = {
    FaultCategory.SCREEN_DAMAGE,
    FaultCategory.BATTERY_ISSUE,
    FaultCategory.CHARGING_PORT_OR_ADAPTER,
    FaultCategory.OVERHEATING,
    FaultCategory.SLOW_PERFORMANCE,
    FaultCategory.DISK_FAILURE,
    FaultCategory.RAM_ISSUE,
    FaultCategory.KEYBOARD_OR_TOUCHPAD,
    FaultCategory.SOFTWARE_INSTALLATION,
    FaultCategory.SOFTWARE_ISSUE,
    FaultCategory.DEVICE_NOT_POWERING_ON,
    FaultCategory.LIQUID_CONTACT,
    FaultCategory.OTHER,
}


def _strip_required(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("Bu alan yalnızca boşluklardan oluşamaz.")
    return stripped


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class CustomerCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(max_length=16)
    email: EmailStr | None = None
    notes: str | None = Field(default=None, max_length=4000)
    whatsapp_consent: bool = False
    sms_consent: bool = False
    preferred_notification_channel: Literal["NONE", "WHATSAPP", "SMS"] | None = None

    @field_validator("full_name", "phone", mode="before")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return _strip_required(value)

    @field_validator("notes", mode="before")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not PHONE_PATTERN.fullmatch(value):
            raise ValueError(
                "Telefon E.164 biçiminde olmalıdır; örnek: +905551234567."
            )
        return value


class CustomerUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=16)
    email: EmailStr | None = None
    notes: str | None = Field(default=None, max_length=4000)
    whatsapp_consent: bool | None = None
    sms_consent: bool | None = None
    preferred_notification_channel: Literal["NONE", "WHATSAPP", "SMS"] | None = None

    @field_validator("full_name", "phone", mode="before")
    @classmethod
    def strip_required_if_present(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value)

    @field_validator("notes", mode="before")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @model_validator(mode="after")
    def validate_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("En az bir müşteri alanı gönderilmelidir.")
        for field_name in ("full_name", "phone"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} null olamaz.")
        if self.phone is not None and not PHONE_PATTERN.fullmatch(self.phone):
            raise ValueError(
                "Telefon E.164 biçiminde olmalıdır; örnek: +905551234567."
            )
        return self


class CustomerRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID | None
    full_name: str
    phone: str
    email: EmailStr | None
    notes: str | None
    whatsapp_consent: bool
    sms_consent: bool
    preferred_notification_channel: str | None
    created_at: datetime
    updated_at: datetime


class ServiceRequestFields(SQLModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    serial_number: str | None = Field(default=None, max_length=160)
    fault_category: FaultCategory
    customer_description: str = Field(min_length=10, max_length=5000)
    device_operational: bool
    touchscreen_operational: bool | None = None
    charging_operational: bool | None = None
    data_loss_risk: bool = False
    liquid_contact: bool = False
    battery_swelling: bool = False
    overheating: bool = False
    burning_smell: bool = False
    electrical_hazard: bool = False
    damage_visible_by_user: bool | None = None
    preferred_date: date | None = None
    preferred_time: time | None = None
    urgent_requested: bool = False

    @field_validator(
        "brand", "model", "serial_number", mode="before"
    )
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("customer_description", mode="before")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return _strip_required(value)

    @model_validator(mode="after")
    def validate_fault_for_device(self) -> Self:
        allowed = (
            PHONE_FAULT_CATEGORIES
            if self.device_type is DeviceType.SMARTPHONE
            else LAPTOP_FAULT_CATEGORIES
        )
        if self.fault_category not in allowed:
            raise ValueError("Arıza kategorisi seçilen cihaz türüyle uyumlu değil.")
        return self


class ServiceRequestCreate(ServiceRequestFields):
    customer_id: UUID | None = None
    assignment_mode: Literal["DIRECT", "POOL"] = "DIRECT"
    requested_business_id: UUID | None = None


class ServiceRequestUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType | None = None
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    serial_number: str | None = Field(default=None, max_length=160)
    fault_category: FaultCategory | None = None
    customer_description: str | None = Field(
        default=None, min_length=10, max_length=5000
    )
    device_operational: bool | None = None
    touchscreen_operational: bool | None = None
    charging_operational: bool | None = None
    data_loss_risk: bool | None = None
    liquid_contact: bool | None = None
    battery_swelling: bool | None = None
    overheating: bool | None = None
    burning_smell: bool | None = None
    electrical_hazard: bool | None = None
    damage_visible_by_user: bool | None = None
    preferred_date: date | None = None
    preferred_time: time | None = None
    urgent_requested: bool | None = None

    @field_validator("brand", "model", "serial_number", mode="before")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("customer_description", mode="before")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value)

    @model_validator(mode="after")
    def require_change(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("En az bir servis talebi alanı gönderilmelidir.")
        non_nullable = {
            "device_type",
            "fault_category",
            "customer_description",
            "device_operational",
            "data_loss_risk",
            "liquid_contact",
            "battery_swelling",
            "overheating",
            "burning_smell",
            "electrical_hazard",
            "urgent_requested",
        }
        null_fields = sorted(
            field_name
            for field_name in self.model_fields_set & non_nullable
            if getattr(self, field_name) is None
        )
        if null_fields:
            raise ValueError("Bu alanlar null olamaz: " + ", ".join(null_fields))
        return self


class BusinessReadPublic(SQLModel):
    id: UUID
    name: str
    sector: str | None
    city: str | None


class PoolRequestRead(SQLModel):
    id: UUID
    device_type: DeviceType
    brand: str | None
    model: str | None
    fault_category: FaultCategory
    short_description: str
    location: str
    created_at: datetime
    tracking_code: str


class ServiceRequestRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID | None
    customer_id: UUID | None
    requester_customer_id: UUID | None = None
    assignment_mode: str = "DIRECT"
    requested_business_id: UUID | None = None
    assigned_business_id: UUID | None = None
    pool_status: str = "NOT_POOLED"
    claimed_at: datetime | None = None
    tracking_code: str
    device_type: DeviceType
    brand: str | None
    model: str | None
    serial_number: str | None
    fault_category: FaultCategory
    customer_description: str
    device_operational: bool
    touchscreen_operational: bool | None
    charging_operational: bool | None
    data_loss_risk: bool
    liquid_contact: bool
    battery_swelling: bool
    overheating: bool
    burning_smell: bool
    electrical_hazard: bool
    damage_visible_by_user: bool | None
    preferred_date: date | None
    preferred_time: time | None
    urgent_requested: bool
    status: ServiceRequestStatus
    public_token: UUID
    created_at: datetime
    updated_at: datetime


class RequestImageRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    service_request_id: UUID
    version_number: int
    original_filename: str
    content_type: str
    file_size_bytes: int
    width_pixels: int
    height_pixels: int
    is_current: bool
    created_at: datetime


class ImageAssessmentCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    analysis_mode: Literal["fast", "detailed"] = "fast"


class ImageAssessmentRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    service_request_id: UUID
    request_image_id: UUID
    analysis_mode: Literal["fast", "detailed"]
    status: Literal["completed", "failed"]
    contract_version: str
    algorithm_version: str | None
    light_score: float | None
    sharpness_score: float | None
    resolution_score: float | None
    total_quality_score: float | None
    photo_sufficient: bool | None
    damage_visibility_summary: str
    provider_latency_ms: int
    error_code: str | None
    error_message: str | None
    created_at: datetime


class ServiceCatalogFields(SQLModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType | None = None
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    fault_category: FaultCategory
    service_name: str = Field(min_length=2, max_length=180)
    minimum_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    maximum_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    minimum_duration_minutes: int = Field(gt=0, le=10_080)
    maximum_duration_minutes: int = Field(gt=0, le=10_080)
    required_part: str | None = Field(default=None, max_length=180)
    is_active: bool = True

    @field_validator("brand", "model", "required_part", mode="before")
    @classmethod
    def strip_optional_catalog_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("service_name", mode="before")
    @classmethod
    def strip_catalog_name(cls, value: str) -> str:
        return _strip_required(value)

    @model_validator(mode="after")
    def validate_catalog_scope_and_ranges(self) -> Self:
        if self.model is not None and (self.brand is None or self.device_type is None):
            raise ValueError("Model kapsamı için cihaz türü ve marka gereklidir.")
        if self.brand is not None and self.device_type is None:
            raise ValueError("Marka kapsamı için cihaz türü gereklidir.")
        if self.maximum_price < self.minimum_price:
            raise ValueError("Azami fiyat asgari fiyattan düşük olamaz.")
        if self.maximum_duration_minutes < self.minimum_duration_minutes:
            raise ValueError("Azami süre asgari süreden düşük olamaz.")
        return self


class ServiceCatalogCreate(ServiceCatalogFields):
    pass


class ServiceCatalogUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType | None = None
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    fault_category: FaultCategory | None = None
    service_name: str | None = Field(default=None, min_length=2, max_length=180)
    minimum_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    maximum_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    minimum_duration_minutes: int | None = Field(default=None, gt=0, le=10_080)
    maximum_duration_minutes: int | None = Field(default=None, gt=0, le=10_080)
    required_part: str | None = Field(default=None, max_length=180)
    is_active: bool | None = None

    @field_validator("brand", "model", "required_part", mode="before")
    @classmethod
    def strip_optional_catalog_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("service_name", mode="before")
    @classmethod
    def strip_catalog_name(cls, value: str | None) -> str | None:
        return None if value is None else _strip_required(value)

    @model_validator(mode="after")
    def require_catalog_change(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("En az bir katalog alanı gönderilmelidir.")
        non_nullable = {
            "fault_category",
            "service_name",
            "minimum_price",
            "maximum_price",
            "minimum_duration_minutes",
            "maximum_duration_minutes",
            "is_active",
        }
        if any(
            field in self.model_fields_set and getattr(self, field) is None
            for field in non_nullable
        ):
            raise ValueError("Zorunlu katalog alanları null olamaz.")
        return self


class ServiceCatalogRead(ServiceCatalogFields):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    created_at: datetime
    updated_at: datetime


class EstimationRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    service_request_id: UUID
    catalog_item_id: UUID | None
    photo_assessment_id: UUID | None
    rule_version: str
    catalog_match_level: Literal["model", "brand", "device", "fault", "none"]
    minimum_price: Decimal | None
    maximum_price: Decimal | None
    minimum_duration_minutes: int | None
    maximum_duration_minutes: int | None
    urgency_score: int
    urgency_level: Literal["normal", "high", "critical"]
    safety_score: int
    safety_level: Literal["low", "medium", "high", "critical"]
    difficulty_score: int
    difficulty_level: Literal["low", "medium", "high"]
    confidence_score: int
    requires_manual_review: bool
    photo_sufficient: bool | None
    reasons: list[str]
    warnings: list[str]
    created_at: datetime


class QuotationCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    estimation_id: UUID


class QuotationUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    quoted_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    quoted_duration_minutes: int | None = Field(default=None, gt=0, le=10_080)
    message: str | None = Field(default=None, min_length=10, max_length=5000)

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: str | None) -> str | None:
        return None if value is None else _strip_required(value)

    @model_validator(mode="after")
    def require_quotation_change(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("En az bir teklif alanı gönderilmelidir.")
        if "message" in self.model_fields_set and self.message is None:
            raise ValueError("Teklif mesajı null olamaz.")
        return self


class QuotationRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    service_request_id: UUID
    estimation_id: UUID
    quotation_number: str
    status: Literal["draft", "waiting_customer", "approved", "rejected"]
    quoted_price: Decimal | None
    quoted_duration_minutes: int | None
    message: str
    created_at: datetime
    updated_at: datetime


class ServiceRequestStatusUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    status: ServiceRequestStatus
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def strip_status_note(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class StatusTransitionResponse(SQLModel):
    service_request: ServiceRequestRead
    notification_outcome: Literal["QUEUED", "SKIPPED_NO_CHANNEL", "SKIPPED_NO_CONSENT", "SKIPPED_INVALID_PHONE", "NOT_REQUIRED"]


class StatusHistoryRead(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    service_request_id: UUID
    previous_status: ServiceRequestStatus | None
    new_status: ServiceRequestStatus
    changed_by_user_id: UUID
    note: str | None
    created_at: datetime


class AppointmentSuggestionRequest(SQLModel):
    model_config = ConfigDict(extra="forbid")

    service_request_id: UUID
    assigned_user_id: UUID | None = None


class AppointmentSuggestionRead(SQLModel):
    assigned_user_id: UUID
    assigned_user_name: str
    starts_at: datetime
    ends_at: datetime
    duration_minutes: int


class AppointmentCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    service_request_id: UUID
    assigned_user_id: UUID
    starts_at: datetime
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("notes", mode="before")
    @classmethod
    def strip_appointment_notes(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("starts_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Randevu başlangıcı timezone bilgisi içermelidir.")
        return value


class AppointmentRead(SQLModel):
    id: UUID
    business_id: UUID
    service_request_id: UUID
    assigned_user_id: UUID
    assigned_user_name: str
    starts_at: datetime
    ends_at: datetime
    status: Literal["scheduled", "cancelled", "completed"]
    notes: str | None
    created_at: datetime
    updated_at: datetime


class WorkOrderCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    service_request_id: UUID
    assigned_user_id: UUID
    notes: str | None = Field(default=None, max_length=8000)

    @field_validator("notes", mode="before")
    @classmethod
    def strip_work_order_notes(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class WorkOrderUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    assigned_user_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=8000)
    actual_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    actual_duration_minutes: int | None = Field(default=None, gt=0, le=100_800)

    @field_validator("notes", mode="before")
    @classmethod
    def strip_updated_notes(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @model_validator(mode="after")
    def require_work_order_change(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("En az bir iş emri alanı gönderilmelidir.")
        if "assigned_user_id" in self.model_fields_set and self.assigned_user_id is None:
            raise ValueError("Atanmış teknisyen null olamaz.")
        return self


class WorkOrderRead(SQLModel):
    id: UUID
    business_id: UUID
    service_request_id: UUID
    assigned_user_id: UUID
    assigned_user_name: str
    priority: Literal["normal", "urgent"]
    status: Literal[
        "APPROVED",
        "APPOINTMENT_SCHEDULED",
        "IN_PROGRESS",
        "WAITING_FOR_PART",
        "COMPLETED",
        "CANCELLED",
    ]
    notes: str | None
    actual_price: Decimal | None
    actual_duration_minutes: int | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DashboardSummaryRead(SQLModel):
    today_appointments: int
    pending_requests: int
    quotations_sent: int
    in_progress_jobs: int
    completed_jobs: int
    today_completed_jobs: int
    revenue_amount: Decimal
    revenue_kind: Literal["actual", "estimated", "none"]
    today_actual_revenue: Decimal
    today_estimated_revenue: Decimal


class DashboardAppointmentRead(SQLModel):
    id: UUID
    service_request_id: UUID
    tracking_code: str
    customer_name: str
    device_name: str
    assigned_user_name: str
    starts_at: datetime
    ends_at: datetime
    status: Literal["scheduled"]


class DashboardTodayRead(SQLModel):
    upcoming_appointments: list[DashboardAppointmentRead]
