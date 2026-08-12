"""Tenant-bound persistence models for the TEKLİFOS core domain."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlmodel import Field, SQLModel

from .domain import (
    DEVICE_TYPE_VALUES,
    FAULT_CATEGORY_VALUES,
    SERVICE_REQUEST_STATUS_VALUES,
    ServiceRequestStatus,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _sql_values(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Customer(SQLModel, table=True):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_customer_id_business"),
        Index("ix_customers_business_created", "business_id", "created_at"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID | None = Field(
        default=None, foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    user_id: UUID | None = Field(
        default=None, foreign_key="user_accounts.id", ondelete="SET NULL", index=True
    )
    full_name: str = Field(max_length=160)
    phone: str = Field(max_length=16)
    email: str | None = Field(default=None, max_length=320)
    city: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )
    whatsapp_consent: bool = Field(default=False)
    sms_consent: bool = Field(default=False)
    preferred_notification_channel: str | None = Field(default=None, max_length=20)


class ServiceRequest(SQLModel, table=True):
    __tablename__ = "service_requests"
    __table_args__ = (
        UniqueConstraint(
            "id", "business_id", name="uq_service_request_id_business"
        ),
        UniqueConstraint(
            "business_id",
            "tracking_code",
            name="uq_service_request_business_tracking",
        ),
        ForeignKeyConstraint(
            ["customer_id", "business_id"],
            ["customers.id", "customers.business_id"],
            name="fk_service_request_customer_business",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            f"device_type IN ({_sql_values(DEVICE_TYPE_VALUES)})",
            name="ck_service_request_device_type",
        ),
        CheckConstraint(
            f"fault_category IN ({_sql_values(FAULT_CATEGORY_VALUES)})",
            name="ck_service_request_fault_category",
        ),
        CheckConstraint(
            f"status IN ({_sql_values(SERVICE_REQUEST_STATUS_VALUES)})",
            name="ck_service_request_status",
        ),
        CheckConstraint(
            "length(customer_description) >= 10",
            name="ck_service_request_description_length",
        ),
        Index(
            "ix_service_requests_business_status",
            "business_id",
            "status",
            "created_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID | None = Field(
        default=None, foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    customer_id: UUID | None = Field(default=None, index=True)
    requester_customer_id: UUID | None = Field(
        default=None, foreign_key="customers.id", ondelete="RESTRICT", index=True
    )
    assignment_mode: str = Field(default="DIRECT", max_length=20)
    requested_business_id: UUID | None = Field(
        default=None, foreign_key="businesses.id", ondelete="RESTRICT", index=True
    )
    assigned_business_id: UUID | None = Field(
        default=None, foreign_key="businesses.id", ondelete="RESTRICT", index=True
    )
    pool_status: str = Field(default="NOT_POOLED", max_length=20)
    claimed_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    tracking_code: str = Field(max_length=32)
    public_token: UUID = Field(default_factory=uuid4, index=True)
    device_type: str = Field(max_length=30)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    serial_number: str | None = Field(default=None, max_length=160)
    fault_category: str = Field(max_length=50)
    customer_description: str = Field(sa_column=Column(Text, nullable=False))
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
    preferred_date: date | None = Field(default=None, sa_type=Date())
    preferred_time: time | None = Field(default=None, sa_type=Time())
    urgent_requested: bool = False
    status: str = Field(default=ServiceRequestStatus.NEW.value, max_length=40)
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class RequestImage(SQLModel, table=True):
    """Immutable, tenant-bound photo version for a service request."""

    __tablename__ = "request_images"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_request_image_id_business"),
        UniqueConstraint(
            "service_request_id",
            "version_number",
            name="uq_request_image_version_number",
        ),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_request_image_request_business",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_request_image_version_positive",
        ),
        Index(
            "uq_request_images_current",
            "service_request_id",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    created_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    version_number: int
    storage_locator: str = Field(max_length=2048)
    original_filename: str = Field(max_length=255)
    content_type: str = Field(max_length=100)
    file_size_bytes: int = Field(ge=1)
    width_pixels: int = Field(ge=1)
    height_pixels: int = Field(ge=1)
    content_sha256: str = Field(max_length=64)
    is_current: bool = True
    storage_deleted_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )


class ImageAssessment(SQLModel, table=True):
    """Auditable CV quality result; failures never contain fabricated scores."""

    __tablename__ = "image_assessments"
    __table_args__ = (
        UniqueConstraint(
            "id", "business_id", name="uq_image_assessment_id_business"
        ),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_image_assessment_request_business",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["request_image_id", "business_id"],
            ["request_images.id", "request_images.business_id"],
            name="fk_image_assessment_image_business",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "analysis_mode IN ('fast', 'detailed')",
            name="ck_image_assessment_mode",
        ),
        CheckConstraint(
            "status IN ('completed', 'failed')",
            name="ck_image_assessment_status",
        ),
        CheckConstraint(
            "provider_latency_ms >= 0",
            name="ck_image_assessment_latency_nonnegative",
        ),
        CheckConstraint(
            "light_score IS NULL OR light_score BETWEEN 0 AND 100",
            name="ck_image_assessment_light_score",
        ),
        CheckConstraint(
            "sharpness_score IS NULL OR sharpness_score BETWEEN 0 AND 100",
            name="ck_image_assessment_sharpness_score",
        ),
        CheckConstraint(
            "resolution_score IS NULL OR resolution_score BETWEEN 0 AND 100",
            name="ck_image_assessment_resolution_score",
        ),
        CheckConstraint(
            "total_quality_score IS NULL OR total_quality_score BETWEEN 0 AND 100",
            name="ck_image_assessment_total_score",
        ),
        CheckConstraint(
            "(status = 'completed' AND light_score IS NOT NULL "
            "AND sharpness_score IS NOT NULL AND resolution_score IS NOT NULL "
            "AND total_quality_score IS NOT NULL) OR "
            "(status = 'failed' AND light_score IS NULL "
            "AND sharpness_score IS NULL AND resolution_score IS NULL "
            "AND total_quality_score IS NULL)",
            name="ck_image_assessment_score_state",
        ),
        Index(
            "ix_image_assessments_request_created",
            "service_request_id",
            "created_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    request_image_id: UUID = Field(index=True)
    requested_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    analysis_mode: str = Field(max_length=20)
    status: str = Field(max_length=20)
    contract_version: str = Field(default="1.0", max_length=20)
    algorithm_version: str | None = Field(default=None, max_length=100)
    light_score: float | None = None
    sharpness_score: float | None = None
    resolution_score: float | None = None
    total_quality_score: float | None = None
    photo_sufficient: bool | None = None
    damage_visibility_summary: str = Field(sa_column=Column(Text, nullable=False))
    provider_latency_ms: int = 0
    error_code: str | None = Field(default=None, max_length=50)
    error_message: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )


class ServiceCatalogItem(SQLModel, table=True):
    __tablename__ = "service_catalog_items"
    __table_args__ = (
        UniqueConstraint(
            "id", "business_id", name="uq_service_catalog_item_id_business"
        ),
        CheckConstraint(
            f"device_type IN ({_sql_values(DEVICE_TYPE_VALUES)})",
            name="ck_service_catalog_device_type",
        ),
        CheckConstraint(
            f"fault_category IN ({_sql_values(FAULT_CATEGORY_VALUES)})",
            name="ck_service_catalog_fault_category",
        ),
        CheckConstraint(
            "minimum_price >= 0 AND maximum_price >= minimum_price",
            name="ck_service_catalog_price_range",
        ),
        CheckConstraint(
            "minimum_duration_minutes > 0 "
            "AND maximum_duration_minutes >= minimum_duration_minutes",
            name="ck_service_catalog_duration_range",
        ),
        Index(
            "ix_service_catalog_match",
            "business_id",
            "device_type",
            "fault_category",
            "is_active",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    device_type: str | None = Field(default=None, max_length=30)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=120)
    fault_category: str = Field(max_length=50)
    service_name: str = Field(max_length=180)
    minimum_price: Decimal = Field(max_digits=12, decimal_places=2)
    maximum_price: Decimal = Field(max_digits=12, decimal_places=2)
    minimum_duration_minutes: int
    maximum_duration_minutes: int
    required_part: str | None = Field(default=None, max_length=180)
    is_active: bool = True
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class Estimation(SQLModel, table=True):
    """Immutable and explainable rule-engine output for one service request."""

    __tablename__ = "estimations"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_estimation_id_business"),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_estimation_request_business",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["catalog_item_id", "business_id"],
            ["service_catalog_items.id", "service_catalog_items.business_id"],
            name="fk_estimation_catalog_business",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["photo_assessment_id", "business_id"],
            ["image_assessments.id", "image_assessments.business_id"],
            name="fk_estimation_assessment_business",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "catalog_match_level IN ('model', 'brand', 'device', 'fault', 'none')",
            name="ck_estimation_match_level",
        ),
        CheckConstraint(
            "urgency_level IN ('normal', 'high', 'critical')",
            name="ck_estimation_urgency_level",
        ),
        CheckConstraint(
            "safety_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_estimation_safety_level",
        ),
        CheckConstraint(
            "difficulty_level IN ('low', 'medium', 'high')",
            name="ck_estimation_difficulty_level",
        ),
        CheckConstraint(
            "urgency_score BETWEEN 0 AND 100 AND safety_score BETWEEN 0 AND 100 "
            "AND difficulty_score BETWEEN 0 AND 100 "
            "AND confidence_score BETWEEN 0 AND 100",
            name="ck_estimation_scores",
        ),
        CheckConstraint(
            "(minimum_price IS NULL AND maximum_price IS NULL) OR "
            "(minimum_price >= 0 AND maximum_price >= minimum_price)",
            name="ck_estimation_price_range",
        ),
        CheckConstraint(
            "(minimum_duration_minutes IS NULL AND maximum_duration_minutes IS NULL) "
            "OR (minimum_duration_minutes > 0 "
            "AND maximum_duration_minutes >= minimum_duration_minutes)",
            name="ck_estimation_duration_range",
        ),
        Index(
            "ix_estimations_request_created",
            "service_request_id",
            "created_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    catalog_item_id: UUID | None = Field(default=None, index=True)
    photo_assessment_id: UUID | None = Field(default=None, index=True)
    requested_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    rule_version: str = Field(default="1.0", max_length=20)
    catalog_match_level: str = Field(max_length=20)
    minimum_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    maximum_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    minimum_duration_minutes: int | None = None
    maximum_duration_minutes: int | None = None
    urgency_score: int
    urgency_level: str = Field(max_length=20)
    safety_score: int
    safety_level: str = Field(max_length=20)
    difficulty_score: int
    difficulty_level: str = Field(max_length=20)
    confidence_score: int
    requires_manual_review: bool
    photo_sufficient: bool | None = None
    reasons: list[str] = Field(sa_column=Column(JSON, nullable=False))
    warnings: list[str] = Field(sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )


class Quotation(SQLModel, table=True):
    """Editable owner quotation linked to an immutable estimation."""

    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_quotation_id_business"),
        UniqueConstraint(
            "business_id",
            "quotation_number",
            name="uq_quotation_business_number",
        ),
        UniqueConstraint("estimation_id", name="uq_quotation_estimation"),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_quotation_request_business",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["estimation_id", "business_id"],
            ["estimations.id", "estimations.business_id"],
            name="fk_quotation_estimation_business",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft', 'waiting_customer', 'approved', 'rejected')",
            name="ck_quotation_status",
        ),
        CheckConstraint(
            "quoted_price IS NULL OR quoted_price >= 0",
            name="ck_quotation_price",
        ),
        CheckConstraint(
            "quoted_duration_minutes IS NULL OR quoted_duration_minutes > 0",
            name="ck_quotation_duration",
        ),
        Index(
            "ix_quotations_request_created",
            "service_request_id",
            "created_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    estimation_id: UUID = Field(index=True)
    created_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    updated_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    quotation_number: str = Field(max_length=32)
    status: str = Field(default="draft", max_length=30)
    quoted_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    quoted_duration_minutes: int | None = None
    message: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class Appointment(SQLModel, table=True):
    """A tenant-bound appointment stored as an absolute UTC time range."""

    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_appointment_id_business"),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_appointment_request_business",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["business_id", "assigned_user_id"],
            ["business_memberships.business_id", "business_memberships.user_id"],
            name="fk_appointment_membership",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'completed')",
            name="ck_appointment_status",
        ),
        CheckConstraint("ends_at > starts_at", name="ck_appointment_time_range"),
        Index(
            "ix_appointments_assignee_range",
            "business_id",
            "assigned_user_id",
            "starts_at",
            "ends_at",
        ),
        Index(
            "uq_appointments_active_request",
            "service_request_id",
            unique=True,
            sqlite_where=text("status = 'scheduled'"),
            postgresql_where=text("status = 'scheduled'"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    assigned_user_id: UUID = Field(index=True)
    created_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    starts_at: datetime = Field(sa_type=DateTime(timezone=True), index=True)
    ends_at: datetime = Field(sa_type=DateTime(timezone=True), index=True)
    status: str = Field(default="scheduled", max_length=20)
    notes: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class WorkOrder(SQLModel, table=True):
    """Operational record whose status follows the central request workflow."""

    __tablename__ = "work_orders"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_work_order_id_business"),
        UniqueConstraint(
            "service_request_id", name="uq_work_order_service_request"
        ),
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_work_order_request_business",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["business_id", "assigned_user_id"],
            ["business_memberships.business_id", "business_memberships.user_id"],
            name="fk_work_order_membership",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "priority IN ('normal', 'urgent')",
            name="ck_work_order_priority",
        ),
        CheckConstraint(
            "status IN ('APPROVED', 'APPOINTMENT_SCHEDULED', 'IN_PROGRESS', "
            "'WAITING_FOR_PART', 'COMPLETED', 'CANCELLED')",
            name="ck_work_order_status",
        ),
        CheckConstraint(
            "actual_price IS NULL OR actual_price >= 0",
            name="ck_work_order_actual_price",
        ),
        CheckConstraint(
            "actual_duration_minutes IS NULL OR actual_duration_minutes > 0",
            name="ck_work_order_actual_duration",
        ),
        Index("ix_work_orders_business_status", "business_id", "status", "created_at"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    assigned_user_id: UUID = Field(index=True)
    created_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    updated_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    priority: str = Field(default="normal", max_length=20)
    status: str = Field(default="APPROVED", max_length=40)
    notes: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    actual_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    actual_duration_minutes: int | None = None
    started_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    completed_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class StatusHistory(SQLModel, table=True):
    """Append-only audit trail for the central service-request state machine."""

    __tablename__ = "status_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_status_history_request_business",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            f"previous_status IS NULL OR previous_status IN ({_sql_values(SERVICE_REQUEST_STATUS_VALUES)})",
            name="ck_status_history_previous",
        ),
        CheckConstraint(
            f"new_status IN ({_sql_values(SERVICE_REQUEST_STATUS_VALUES)})",
            name="ck_status_history_new",
        ),
        Index(
            "ix_status_history_request_created",
            "service_request_id",
            "created_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    service_request_id: UUID = Field(index=True)
    previous_status: str | None = Field(default=None, max_length=40)
    new_status: str = Field(max_length=40)
    changed_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    note: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )


class TeklifosIdempotencyRecord(SQLModel, table=True):
    __tablename__ = "teklifos_idempotency_records"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "actor_user_id",
            "operation",
            "idempotency_key_hash",
            name="uq_teklifos_idempotency_scope_key",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    operation: str = Field(max_length=50)
    idempotency_key_hash: str = Field(max_length=64)
    request_fingerprint: str = Field(max_length=64)
    resource_type: str = Field(max_length=50)
    resource_id: UUID = Field(index=True)
    response_snapshot: dict[str, Any] = Field(
        sa_column=Column(JSON, nullable=False)
    )
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )


class NotificationOutbox(SQLModel, table=True):
    __tablename__ = "notification_outbox"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID | None = Field(default=None, index=True)
    service_request_id: UUID = Field(index=True)
    customer_id: UUID = Field(index=True)
    status_history_id: UUID | None = Field(default=None, index=True)
    channel: str = Field(max_length=20)
    event_type: str = Field(max_length=50)
    recipient: str = Field(max_length=50)
    message: str = Field(sa_column=Column(Text, nullable=False))
    provider: str = Field(max_length=50)
    status: str = Field(max_length=20, index=True)
    provider_message_id: str | None = Field(default=None, max_length=255)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    idempotency_key: str = Field(max_length=255, unique=True)
    attempt_count: int = Field(default=0)
    last_attempt_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )
    sent_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True)
    )

class AssignmentHistory(SQLModel, table=True):
    """Audit trail for service request assignments between customers and businesses."""
    __tablename__ = "assignment_history"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    service_request_id: UUID = Field(foreign_key="service_requests.id", ondelete="CASCADE", index=True)
    customer_id: UUID | None = Field(default=None, foreign_key="customers.id", ondelete="RESTRICT")
    previous_business_id: UUID | None = Field(default=None, foreign_key="businesses.id", ondelete="RESTRICT")
    new_business_id: UUID | None = Field(default=None, foreign_key="businesses.id", ondelete="RESTRICT")
    action: str = Field(max_length=50)
    created_at: datetime = Field(
        default_factory=_utc_now, sa_type=DateTime(timezone=True), index=True
    )
