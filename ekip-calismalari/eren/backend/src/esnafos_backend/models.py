"""Relational tables for accounts, workspaces, plans, and campaigns."""

from __future__ import annotations

from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Time,
    UniqueConstraint,
    text,
)
from sqlmodel import Field, SQLModel

from .analysis_contracts import ANALYSIS_CONTRACT_VERSION


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserAccount(SQLModel, table=True):
    """A global login that may belong to multiple business workspaces."""

    __tablename__ = "user_accounts"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=320)
    display_name: str = Field(max_length=120)
    phone_number: str | None = Field(
        default=None, index=True, max_length=16
    )
    password_hash: str
    is_active: bool = True
    email_verified_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    phone_verified_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class Business(SQLModel, table=True):
    """The shared pool containing products, campaigns, and team usage."""

    __tablename__ = "businesses"
    __table_args__ = (
        CheckConstraint(
            "default_profit_target_percentage BETWEEN -50 AND 100",
            name="ck_business_profit_target_range",
        ),
        CheckConstraint(
            "max_automatic_discount_percentage BETWEEN 0 AND 100",
            name="ck_business_max_discount_range",
        ),
        CheckConstraint(
            "working_start_time < working_end_time",
            name="ck_business_working_hours",
        ),
        CheckConstraint(
            "default_slot_minutes BETWEEN 5 AND 480",
            name="ck_business_default_slot_minutes",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(index=True, max_length=120)
    sector: str = Field(max_length=100)
    city: str = Field(max_length=100)
    phone_number: str | None = Field(default=None, max_length=16)
    email: str | None = Field(default=None, max_length=320)
    address: str | None = Field(default=None, max_length=500)
    working_start_time: time = Field(default=time(9, 0), sa_type=Time())
    working_end_time: time = Field(default=time(18, 0), sa_type=Time())
    default_slot_minutes: int = 30
    admin_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    default_profit_target_percentage: Decimal = Field(
        default=Decimal(0), max_digits=5, decimal_places=2
    )
    max_automatic_discount_percentage: Decimal = Field(
        default=Decimal(30), max_digits=5, decimal_places=2
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class BusinessMembership(SQLModel, table=True):
    """A user's role and access state inside one business workspace."""

    __tablename__ = "business_memberships"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "user_id", name="uq_business_membership_business_user"
        ),
        CheckConstraint(
            "role IN ('admin', 'editor', 'viewer')",
            name="ck_business_membership_role",
        ),
        Index(
            "uq_business_membership_active_admin",
            "business_id",
            unique=True,
            sqlite_where=text("role = 'admin' AND is_active = 1"),
            postgresql_where=text("role = 'admin' AND is_active"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="CASCADE", index=True
    )
    role: str = Field(max_length=20)
    is_active: bool = True
    joined_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class PlanDefinition(SQLModel, table=True):
    __tablename__ = "plan_definitions"
    __table_args__ = (
        CheckConstraint(
            "product_limit >= 0 "
            "AND monthly_campaign_recommendation_limit >= 0 "
            "AND monthly_image_analysis_limit >= 0 "
            "AND product_image_storage_limit_bytes >= 0 "
            "AND product_image_version_limit >= 1 "
            "AND hourly_product_image_upload_limit >= 1 "
            "AND active_qr_campaign_limit >= 0 "
            "AND team_member_limit >= 1 "
            "AND (history_days IS NULL OR history_days >= 1)",
            name="ck_plan_limits_valid",
        ),
    )

    code: str = Field(primary_key=True, max_length=30)
    name: str = Field(max_length=80)
    is_premium: bool = False
    product_limit: int
    monthly_campaign_recommendation_limit: int
    monthly_image_analysis_limit: int
    product_image_storage_limit_bytes: int = Field(
        default=100 * 1024 * 1024,
        sa_type=BigInteger,
    )
    product_image_version_limit: int = 30
    hourly_product_image_upload_limit: int = 20
    active_qr_campaign_limit: int
    team_member_limit: int
    history_days: int | None = None


class BusinessSubscription(SQLModel, table=True):
    __tablename__ = "business_subscriptions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True, unique=True
    )
    plan_code: str = Field(
        foreign_key="plan_definitions.code", ondelete="RESTRICT"
    )
    status: str = Field(default="active", max_length=20)
    period_started_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    period_ends_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class UsageEvent(SQLModel, table=True):
    __tablename__ = "usage_events"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    metric: str = Field(index=True, max_length=50)
    quantity: int = Field(default=1)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class VerificationChallenge(SQLModel, table=True):
    __tablename__ = "verification_challenges"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="CASCADE", index=True
    )
    channel: str = Field(index=True, max_length=20)
    secret_hash: str = Field(index=True, max_length=64)
    status: str = Field(default="pending", index=True, max_length=20)
    failed_attempts: int = 0
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    used_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class FreeTrialClaim(SQLModel, table=True):
    __tablename__ = "free_trial_claims"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    phone_hash: str = Field(unique=True, index=True, max_length=64)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="RESTRICT", unique=True, index=True
    )
    claimed_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    claimed_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class VerifiedPhoneIdentity(SQLModel, table=True):
    """A verified phone may be controlled by exactly one global account."""

    __tablename__ = "verified_phone_identities"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    phone_hash: str = Field(unique=True, index=True, max_length=64)
    user_id: UUID = Field(
        foreign_key="user_accounts.id",
        ondelete="CASCADE",
        unique=True,
        index=True,
    )
    verified_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class RegistrationAttempt(SQLModel, table=True):
    """Pseudonymous signals used to slow automated account farming."""

    __tablename__ = "registration_attempts"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    ip_hash: str = Field(index=True, max_length=64)
    device_hash: str = Field(index=True, max_length=64)
    outcome: str = Field(default="started", index=True, max_length=30)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class TeamInvitation(SQLModel, table=True):
    __tablename__ = "team_invitations"

    __table_args__ = (
        CheckConstraint(
            "role IN ('editor', 'viewer')", name="ck_team_invitation_role"
        ),
        Index(
            "uq_team_invitation_pending_business_email",
            "business_id",
            "email",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    invited_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    email: str = Field(index=True, max_length=320)
    role: str = Field(max_length=20)
    token_hash: str = Field(unique=True, index=True)
    status: str = Field(default="pending", max_length=20)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class ActivityLog(SQLModel, table=True):
    __tablename__ = "activity_logs"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    action: str = Field(index=True, max_length=80)
    entity_type: str = Field(max_length=50)
    entity_id: UUID | None = Field(default=None, index=True)
    details: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class Product(SQLModel, table=True):
    __tablename__ = "products"

    __table_args__ = (
        UniqueConstraint(
            "id", "business_id", name="uq_product_id_business"
        ),
        CheckConstraint(
            "price > 0 AND cost >= 0 AND stock BETWEEN 0 AND 1000000",
            name="ck_product_financial_quantity_bounds",
        ),
        CheckConstraint(
            "profit_target_percentage IS NULL "
            "OR profit_target_percentage BETWEEN -50 AND 100",
            name="ck_product_profit_target_range",
        ),
        CheckConstraint(
            "max_automatic_discount_percentage IS NULL "
            "OR max_automatic_discount_percentage BETWEEN 0 AND 100",
            name="ck_product_max_discount_range",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    name: str = Field(index=True, max_length=160)
    category: str = Field(max_length=120)
    price: Decimal = Field(max_digits=12, decimal_places=2)
    cost: Decimal = Field(max_digits=12, decimal_places=2)
    stock: int
    profit_target_percentage: Decimal | None = Field(
        default=None, max_digits=5, decimal_places=2
    )
    max_automatic_discount_percentage: Decimal | None = Field(
        default=None, max_digits=5, decimal_places=2
    )
    image_url: str | None = Field(default=None, max_length=2048)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class ProductCreationRequest(SQLModel, table=True):
    """A durable response ledger for idempotent product creation."""

    __tablename__ = "product_creation_requests"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "actor_user_id",
            "idempotency_key_hash",
            name="uq_product_creation_request_scope_key",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    idempotency_key_hash: str = Field(max_length=64)
    request_fingerprint: str = Field(max_length=64)
    # This intentionally remains a historical identifier rather than a
    # foreign key. Deleting a product must not delete the retry ledger.
    product_id: UUID = Field(index=True)
    response_snapshot: dict[str, Any] = Field(
        sa_column=Column(JSON, nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class ProductImageVersion(SQLModel, table=True):
    """Immutable product-image history used by analysis and future ML training."""

    __tablename__ = "product_image_versions"
    __table_args__ = (
        UniqueConstraint(
            "product_id",
            "version_number",
            name="uq_product_image_version_number",
        ),
        ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["products.id", "products.business_id"],
            name="fk_product_image_product_business",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_product_image_version_positive",
        ),
        CheckConstraint(
            "change_number >= 0",
            name="ck_product_image_change_nonnegative",
        ),
        CheckConstraint(
            "source_type IN ('url', 'upload')",
            name="ck_product_image_source_type",
        ),
        Index(
            "uq_product_image_versions_current",
            "product_id",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    product_id: UUID = Field(index=True)
    created_by_user_id: UUID | None = Field(
        default=None,
        foreign_key="user_accounts.id",
        ondelete="RESTRICT",
        index=True,
    )
    version_number: int
    change_number: int
    source_type: str = Field(max_length=20)
    storage_locator: str = Field(max_length=2048)
    original_filename: str | None = Field(default=None, max_length=255)
    content_type: str | None = Field(default=None, max_length=100)
    file_size_bytes: int | None = Field(default=None, ge=1)
    width_pixels: int | None = Field(default=None, ge=1)
    height_pixels: int | None = Field(default=None, ge=1)
    content_sha256: str | None = Field(default=None, max_length=64)
    is_current: bool = True
    credit_due: bool = False
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class FileCleanupTask(SQLModel, table=True):
    """Durable outbox entry for storage deletion after a database commit."""

    __tablename__ = "file_cleanup_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_file_cleanup_task_status",
        ),
        CheckConstraint("attempts >= 0", name="ck_file_cleanup_task_attempts"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    storage_locator: str = Field(max_length=2048)
    status: str = Field(default="pending", max_length=20, index=True)
    attempts: int = Field(default=0)
    last_error: str | None = Field(default=None, max_length=200)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class AnalysisRun(SQLModel, table=True):
    """One auditable fast/detailed analysis attempt, including safe failures."""

    __tablename__ = "analysis_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["products.id", "products.business_id"],
            name="fk_analysis_run_product_business",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "business_id", name="uq_analysis_run_id_business"),
        CheckConstraint(
            "trigger_source IN ('product', 'campaign')",
            name="ck_analysis_run_trigger_source",
        ),
        CheckConstraint(
            "analysis_mode IN ('fast', 'detailed')",
            name="ck_analysis_run_mode",
        ),
        CheckConstraint(
            "status IN ('queued', 'cv_running', 'ml_running', 'completed', 'failed')",
            name="ck_analysis_run_status",
        ),
        CheckConstraint(
            "provider_latency_ms IS NULL OR provider_latency_ms >= 0",
            name="ck_analysis_run_latency_nonnegative",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    product_id: UUID = Field(index=True)
    product_image_version_id: UUID | None = Field(
        default=None,
        foreign_key="product_image_versions.id",
        ondelete="SET NULL",
        index=True,
    )
    requested_by_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    trigger_source: str = Field(max_length=20)
    analysis_mode: str = Field(max_length=20)
    status: str = Field(default="queued", max_length=20, index=True)
    contract_version: str = Field(
        default=ANALYSIS_CONTRACT_VERSION,
        max_length=20,
    )
    input_snapshot: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    image_analysis: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    ml_prediction: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    analysis_sources: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    model_versions: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    provider_latency_ms: int | None = Field(default=None)
    error_code: str | None = Field(default=None, max_length=80)
    error_message: str | None = Field(default=None, max_length=500)
    warnings: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    started_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )
    completed_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class AnalysisUsageLedger(SQLModel, table=True):
    """Why an analysis was free or charged; secrets and raw identity stay out."""

    __tablename__ = "analysis_usage_ledger"
    __table_args__ = (
        ForeignKeyConstraint(
            ["analysis_run_id", "business_id"],
            ["analysis_runs.id", "analysis_runs.business_id"],
            name="fk_analysis_usage_run_business",
            ondelete="CASCADE",
        ),
        UniqueConstraint("analysis_run_id", name="uq_analysis_usage_run"),
        CheckConstraint(
            "charged_quantity >= 0 AND charged_quantity <= 100",
            name="ck_analysis_usage_quantity",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    analysis_run_id: UUID = Field(index=True)
    product_image_version_id: UUID | None = Field(
        default=None,
        foreign_key="product_image_versions.id",
        ondelete="SET NULL",
        index=True,
    )
    metric: str = Field(default="image_analysis", max_length=40)
    charged_quantity: int = 0
    policy_code: str = Field(max_length=80)
    reason: str = Field(max_length=200)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class ProductAnalysisRequest(SQLModel, table=True):
    """Durable product-analysis result for safe mobile/network retries."""

    __tablename__ = "product_analysis_requests"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "actor_user_id",
            "product_id",
            "idempotency_key_hash",
            name="uq_product_analysis_request_scope_key",
        ),
        CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_product_analysis_request_status",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    product_id: UUID = Field(
        foreign_key="products.id", ondelete="CASCADE", index=True
    )
    idempotency_key_hash: str = Field(max_length=64)
    request_fingerprint: str = Field(max_length=64)
    status: str = Field(default="pending", max_length=20, index=True)
    analysis_run_id: UUID | None = Field(
        default=None,
        foreign_key="analysis_runs.id",
        ondelete="CASCADE",
        index=True,
    )
    response_snapshot: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class Campaign(SQLModel, table=True):
    __tablename__ = "campaigns"

    __table_args__ = (
        ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["products.id", "products.business_id"],
            name="fk_campaign_product_business",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "discount_value IS NULL OR discount_value >= 0",
            name="ck_campaign_discount_nonnegative",
        ),
        CheckConstraint(
            "discounted_price IS NULL OR discounted_price >= 0",
            name="ck_campaign_price_nonnegative",
        ),
        CheckConstraint(
            "qr_view_count >= 0 AND redemption_count >= 0 "
            "AND sold_quantity >= 0 AND realized_revenue >= 0",
            name="ck_campaign_metrics_nonnegative",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    product_id: UUID = Field(index=True)
    status: str = Field(default="preview", max_length=30)
    discount_type: str | None = Field(default=None, max_length=30)
    discount_value: Decimal | None = Field(default=None, max_digits=12, decimal_places=2)
    discounted_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    owner_override: bool = False
    recommendation_request_key_hash: str | None = Field(
        default=None, unique=True, index=True, max_length=64
    )
    public_code: str | None = Field(default=None, unique=True, index=True, max_length=64)
    published_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    qr_view_count: int = Field(default=0, ge=0)
    redemption_count: int = Field(default=0, ge=0)
    sold_quantity: int = Field(default=0, ge=0)
    realized_revenue: Decimal = Field(
        default=Decimal("0.00"), max_digits=14, decimal_places=2
    )
    performance_notes: str | None = Field(default=None, max_length=2000)
    goals: list[dict[str, Any]] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    decision_details: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class CampaignAnalysisLink(SQLModel, table=True):
    """The immutable analysis run used to produce one persisted campaign."""

    __tablename__ = "campaign_analysis_links"
    __table_args__ = (
        UniqueConstraint("campaign_id", name="uq_campaign_analysis_campaign"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    campaign_id: UUID = Field(
        foreign_key="campaigns.id", ondelete="CASCADE", index=True
    )
    analysis_run_id: UUID = Field(
        foreign_key="analysis_runs.id", ondelete="RESTRICT", index=True
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class ModelTrainingConsentEvent(SQLModel, table=True):
    """Append-only, versioned opt-in/withdrawal evidence for secondary ML use."""

    __tablename__ = "model_training_consent_events"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('granted', 'revoked')",
            name="ck_model_training_consent_decision",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    decision: str = Field(max_length=20, index=True)
    policy_version: str = Field(max_length=40)
    notice_sha256: str = Field(max_length=64)
    scopes: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True), index=True
    )


class PublicCouponView(SQLModel, table=True):
    """One privacy-preserving unique public campaign view per time window."""

    __tablename__ = "public_coupon_views"
    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "visitor_hash",
            "window_started_at",
            name="uq_public_coupon_view_campaign_visitor_window",
        ),
        Index(
            "ix_public_coupon_views_campaign_source_window",
            "campaign_id",
            "source_hash",
            "window_started_at",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    campaign_id: UUID = Field(
        foreign_key="campaigns.id", ondelete="CASCADE", index=True
    )
    source_hash: str = Field(index=True, max_length=64)
    visitor_hash: str = Field(index=True, max_length=64)
    window_started_at: datetime = Field(
        sa_type=DateTime(timezone=True), index=True
    )
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class CampaignRedemptionRequest(SQLModel, table=True):
    """A committed cashier action keyed for safe network retries."""

    __tablename__ = "campaign_redemption_requests"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "actor_user_id",
            "campaign_id",
            "action",
            "idempotency_key_hash",
            name="uq_campaign_redemption_request_scope_key",
        ),
        CheckConstraint(
            "action IN ('redeem', 'reverse')",
            name="ck_campaign_redemption_request_action",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    business_id: UUID = Field(
        foreign_key="businesses.id", ondelete="CASCADE", index=True
    )
    actor_user_id: UUID = Field(
        foreign_key="user_accounts.id", ondelete="RESTRICT", index=True
    )
    campaign_id: UUID = Field(
        foreign_key="campaigns.id", ondelete="CASCADE", index=True
    )
    action: str = Field(max_length=20)
    idempotency_key_hash: str = Field(max_length=64)
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
