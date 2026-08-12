"""Validated API request and response models."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import ConfigDict, EmailStr, field_validator, model_validator
from sqlmodel import Field, SQLModel

MAX_QUANTITY = 1_000_000_000


class RegistrationType(str, Enum):
    INDIVIDUAL = "individual"
    BUSINESS = "business"
    CUSTOMER = "customer"


class MembershipRole(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class InvitationRole(str, Enum):
    EDITOR = "editor"
    VIEWER = "viewer"


class CampaignGoalName(str, Enum):
    MAXIMIZE_PROFIT = "maximize_profit"
    CLEAR_STOCK = "clear_stock"
    INCREASE_SALES = "increase_sales"
    BALANCED = "balanced"


class CampaignDiscountType(str, Enum):
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"


class RedemptionAction(str, Enum):
    REDEEM = "redeem"
    REVERSE = "reverse"


class CampaignSelectionType(str, Enum):
    MAIN = "main"
    ALTERNATIVE = "alternative"
    USER_OVERRIDE = "user_override"


class AnalysisMode(str, Enum):
    FAST = "fast"
    DETAILED = "detailed"


class UserRegistration(SQLModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=120)
    registration_type: RegistrationType
    business_name: str | None = Field(default=None, min_length=2, max_length=120)
    business_sector: str | None = Field(default=None, min_length=2, max_length=100)
    business_city: str | None = Field(default=None, min_length=2, max_length=100)
    phone_number: str | None = Field(
        default=None, max_length=16
    )
    captcha_token: str | None = Field(default=None, max_length=2048)

    @field_validator(
        "display_name",
        "business_name",
        "business_sector",
        "business_city",
        "phone_number",
        mode="before",
    )
    @classmethod
    def strip_registration_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Metin alanları yalnızca boşluklardan oluşamaz.")
        return stripped

    @model_validator(mode="after")
    def validate_registration_type(self) -> UserRegistration:
        if self.phone_number and not re.fullmatch(r"^\+[1-9]\d{7,14}$", self.phone_number):
            raise ValueError("Telefon E.164 biçiminde olmalıdır; örnek: +905551234567.")
        business_fields = {
            "business_name": self.business_name,
            "business_sector": self.business_sector,
            "business_city": self.business_city,
            "phone_number": self.phone_number,
        }
        if self.registration_type is RegistrationType.BUSINESS:
            missing = [name for name, value in business_fields.items() if not value]
            if missing:
                raise ValueError(
                    "İşletme kaydında ad, sektör, şehir ve telefon zorunludur."
                )
        elif self.registration_type is RegistrationType.CUSTOMER:
            if any([self.business_name, self.business_sector, self.business_city]):
                raise ValueError("Müşteri kaydında işletme alanları gönderilmemelidir.")
            if not self.phone_number:
                raise ValueError("Müşteri kaydında telefon numarası zorunludur.")
        elif any(business_fields.values()):
            raise ValueError(
                "Bireysel kayıtta işletme alanları ve telefon gönderilmemelidir."
            )
        return self


class LoginRequest(SQLModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class WorkspaceRead(SQLModel):
    id: UUID
    name: str
    role: MembershipRole
    plan_code: str
    subscription_status: str


class BusinessSettingsRead(SQLModel):
    business_id: UUID
    default_profit_target_percentage: Decimal
    max_automatic_discount_percentage: Decimal


class BusinessSettingsUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    default_profit_target_percentage: Decimal | None = Field(
        default=None, ge=-50, le=100
    )
    max_automatic_discount_percentage: Decimal | None = Field(
        default=None, ge=0, le=100
    )

    @model_validator(mode="after")
    def require_non_null_change(self) -> BusinessSettingsUpdate:
        if not self.model_fields_set:
            raise ValueError("En az bir işletme ayarı gönderilmelidir.")
        null_fields = [
            field_name
            for field_name in self.model_fields_set
            if getattr(self, field_name) is None
        ]
        if null_fields:
            raise ValueError(
                "İşletme ayarları null olamaz: " + ", ".join(sorted(null_fields))
            )
        return self


class AccountRead(SQLModel):
    id: UUID
    email: EmailStr
    display_name: str
    email_verified: bool
    phone_verified: bool
    workspaces: list[WorkspaceRead]


class TokenResponse(SQLModel):
    access_token: str
    token_type: str = "bearer"
    account: AccountRead


class TeamInvitationCreate(SQLModel):
    email: EmailStr
    role: InvitationRole


class TeamInvitationCreated(SQLModel):
    id: UUID
    email: EmailStr
    role: InvitationRole
    expires_at: datetime
    invite_token: str
    invite_link: str


class TeamInvitationRead(SQLModel):
    id: UUID
    email: EmailStr
    role: InvitationRole
    status: str
    expires_at: datetime
    created_at: datetime


class TeamInvitationAccept(SQLModel):
    token: str = Field(min_length=32, max_length=256)


class TeamMemberRead(SQLModel):
    user_id: UUID
    email: EmailStr
    display_name: str
    role: MembershipRole
    joined_at: datetime


class TeamMemberRoleUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    role: InvitationRole


class AdminTransferRequest(SQLModel):
    new_admin_user_id: UUID


class ActivityRead(SQLModel):
    id: UUID
    actor_user_id: UUID
    action: str
    entity_type: str
    entity_id: UUID | None
    details: dict
    created_at: datetime


class PlanRead(SQLModel):
    code: str
    name: str
    is_premium: bool
    product_limit: int
    monthly_campaign_recommendation_limit: int
    monthly_image_analysis_limit: int
    active_qr_campaign_limit: int
    team_member_limit: int
    history_days: int | None


class UsageCounter(SQLModel):
    used: int
    limit: int


class AccountUsageRead(SQLModel):
    plan_code: str
    subscription_status: str
    ai_features_enabled: bool
    products: UsageCounter
    campaign_recommendations: UsageCounter
    image_analyses: UsageCounter
    active_qr_campaigns: UsageCounter
    team_members: UsageCounter


class VerificationDispatchRead(SQLModel):
    channel: str
    expires_at: datetime
    message: str
    development_secret: str | None = None


class VerificationConfirm(SQLModel):
    secret: str = Field(min_length=6, max_length=128)


class VerificationStatusRead(SQLModel):
    email_verified: bool
    phone_verified: bool
    free_plan_activated: bool


class ProductCreate(SQLModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=120)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    cost: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    stock: int = Field(ge=0, le=MAX_QUANTITY)
    profit_target_percentage: Decimal | None = Field(default=None, ge=-50, le=100)
    max_automatic_discount_percentage: Decimal | None = Field(
        default=None, ge=0, le=100
    )
    image_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name", "category", mode="before")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("Ürün adı ve kategori yalnızca boşluklardan oluşamaz.")
        return stripped

    @field_validator("image_url", mode="before")
    @classmethod
    def strip_optional_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Görsel adresi yalnızca boşluklardan oluşamaz.")
        return stripped


class ProductUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    stock: int | None = Field(default=None, ge=0, le=MAX_QUANTITY)
    profit_target_percentage: Decimal | None = Field(default=None, ge=-50, le=100)
    max_automatic_discount_percentage: Decimal | None = Field(
        default=None, ge=0, le=100
    )
    image_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name", "category", mode="before")
    @classmethod
    def strip_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Ürün adı ve kategori yalnızca boşluklardan oluşamaz.")
        return stripped

    @field_validator("image_url", mode="before")
    @classmethod
    def strip_optional_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Görsel adresi yalnızca boşluklardan oluşamaz.")
        return stripped

    @model_validator(mode="after")
    def reject_explicit_null_for_required_columns(self) -> ProductUpdate:
        required_columns = {"name", "category", "price", "cost", "stock"}
        null_columns = [
            field_name
            for field_name in required_columns & self.model_fields_set
            if getattr(self, field_name) is None
        ]
        if null_columns:
            raise ValueError(
                "Zorunlu ürün alanları null olamaz: "
                + ", ".join(sorted(null_columns))
            )
        return self


class ProductRead(SQLModel):
    id: UUID
    business_id: UUID
    name: str
    category: str
    price: Decimal
    cost: Decimal
    stock: int
    profit_target_percentage: Decimal | None
    max_automatic_discount_percentage: Decimal | None
    image_url: str | None
    created_at: datetime
    updated_at: datetime


class ProductImageVersionRead(SQLModel):
    id: UUID
    product_id: UUID
    version_number: int
    change_number: int
    source_type: str
    original_filename: str | None
    content_type: str | None
    file_size_bytes: int | None
    width_pixels: int | None
    height_pixels: int | None
    is_current: bool
    credit_due: bool
    created_at: datetime


class ProductImagePruneRead(SQLModel):
    deleted_versions: int
    scheduled_reclaim_bytes: int
    retained_referenced_versions: int


class ProductAnalysisCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    analysis_mode: AnalysisMode = AnalysisMode.FAST
    demo_mode: bool = False


class ProductAnalysisRead(SQLModel):
    analysis_run_id: UUID
    product_id: UUID
    image_version_id: UUID
    image_version_number: int
    image_change_number: int
    image_is_current: bool
    analysis_mode: AnalysisMode
    status: str
    source: str
    image_analysis: CampaignImageAnalysisInput | None
    warnings: list[str]
    charged_quantity: int
    credit_due: bool
    created_at: datetime


class ModelTrainingConsentUpdate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    granted: bool
    acknowledged: bool = False
    policy_version: str | None = Field(default=None, min_length=1, max_length=40)
    notice_sha256: str | None = Field(
        default=None,
        min_length=64,
        max_length=64,
    )

    @field_validator("notice_sha256")
    @classmethod
    def validate_notice_sha256(cls, value: str | None) -> str | None:
        if value is not None and any(character not in "0123456789abcdef" for character in value):
            raise ValueError("İzin metni özeti küçük harfli SHA-256 olmalıdır.")
        return value

    @model_validator(mode="after")
    def require_explicit_grant_acknowledgement(self) -> ModelTrainingConsentUpdate:
        if self.granted and not self.acknowledged:
            raise ValueError(
                "Model geliştirme izni açıkça okunup onaylanmalıdır."
            )
        if self.granted and (
            self.policy_version is None or self.notice_sha256 is None
        ):
            raise ValueError(
                "Model geliştirme izni için okunan politika sürümü ve metin özeti gereklidir."
            )
        return self


class ModelTrainingConsentRead(SQLModel):
    granted: bool
    renewal_required: bool
    policy_version: str
    notice_sha256: str
    scopes: list[str]
    notice: str
    decided_at: datetime | None
    decided_by_user_id: UUID | None


class CampaignGoalInput(SQLModel):
    model_config = ConfigDict(extra="forbid")

    goal: CampaignGoalName
    priority: int = Field(ge=1, le=4)


class CampaignManualDiscountInput(SQLModel):
    model_config = ConfigDict(extra="forbid")

    discount_type: CampaignDiscountType
    value: Decimal = Field(ge=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def validate_discount_value(self) -> CampaignManualDiscountInput:
        if (
            self.discount_type is CampaignDiscountType.PERCENTAGE
            and (
                self.value != self.value.to_integral_value()
                or self.value > 100
            )
        ):
            raise ValueError("Yüzdelik indirim 0-100 arasında tam sayı olmalıdır.")
        return self


class CampaignImageAnalysisInput(SQLModel):
    """Bounded image-analysis contract accepted from the integration layer."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    photo_quality_score: float = Field(ge=0, le=100)
    light_score: float = Field(ge=0, le=100)
    sharpness_score: float = Field(ge=0, le=100)
    background_score: float = Field(ge=0, le=100)
    product_visibility_score: float = Field(ge=0, le=100)
    framing_score: float | None = Field(default=None, ge=0, le=100)


class CVProviderImageAnalysis(CampaignImageAnalysisInput):
    """Strict provider response with an auditable implementation version."""

    algorithm_version: str = Field(min_length=1, max_length=80)


class CampaignCandidateInput(SQLModel):
    """One bounded, timezone-aware ML scheduling candidate."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    campaign_start: datetime
    campaign_end: datetime
    share_time: datetime
    platform: str = Field(min_length=1, max_length=64)
    predicted_success_probability: float = Field(ge=0, le=1)
    expected_sales: float | None = Field(default=None, ge=0, le=1_000_000)

    @field_validator("platform", mode="before")
    @classmethod
    def normalize_platform(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("Kampanya platformu yalnızca boşluklardan oluşamaz.")
        return stripped

    @model_validator(mode="after")
    def validate_schedule(self) -> CampaignCandidateInput:
        values = (self.share_time, self.campaign_start, self.campaign_end)
        if any(value.tzinfo is None or value.utcoffset() is None for value in values):
            raise ValueError("Kampanya zamanları saat dilimi içermelidir.")
        if not self.share_time <= self.campaign_start < self.campaign_end:
            raise ValueError(
                "Zaman sırası paylaşım <= kampanya başlangıcı < kampanya bitişi olmalıdır."
            )
        return self


class CampaignMLPredictionInput(SQLModel):
    """Bounded ML output; arbitrary recursive JSON is deliberately rejected."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    sales_potential: str = Field(min_length=1, max_length=64)
    stock_risk: str = Field(min_length=1, max_length=64)
    campaign_success_probability: float = Field(ge=0, le=1)
    baseline_expected_sales: float | None = Field(
        default=None, ge=0, le=1_000_000
    )
    campaign_expected_sales: float | None = Field(
        default=None, ge=0, le=1_000_000
    )
    suggested_goal: CampaignGoalName | None = None
    suggested_goal_confidence: float | None = Field(default=None, ge=0, le=1)
    campaign_candidates: list[CampaignCandidateInput] | None = Field(
        default=None, min_length=1, max_length=20
    )

    @field_validator("sales_potential", "stock_risk", mode="before")
    @classmethod
    def normalize_prediction_text(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError("ML metin alanları yalnızca boşluklardan oluşamaz.")
        return stripped

    @model_validator(mode="after")
    def validate_suggested_goal_pair(self) -> CampaignMLPredictionInput:
        if (self.suggested_goal is None) != (
            self.suggested_goal_confidence is None
        ):
            raise ValueError(
                "ML amaç önerisi ile güven skoru birlikte gönderilmelidir."
            )
        return self


class CampaignRecommendationCreate(SQLModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    profit_target_percentage: Decimal | None = Field(default=None, ge=-50, le=100)
    max_automatic_discount_percentage: Decimal | None = Field(
        default=None, ge=0, le=100
    )
    goals: list[CampaignGoalInput] = Field(min_length=1, max_length=4)
    manual_discount: CampaignManualDiscountInput | None = None
    analysis_mode: AnalysisMode = AnalysisMode.FAST
    image_analysis: CampaignImageAnalysisInput | None = None
    ml_prediction: CampaignMLPredictionInput | None = None
    demo_mode: bool = False

    @model_validator(mode="after")
    def validate_goal_order(self) -> CampaignRecommendationCreate:
        if len({item.goal for item in self.goals}) != len(self.goals):
            raise ValueError("Kampanya amaçları benzersiz olmalıdır.")
        if [item.priority for item in self.goals] != list(
            range(1, len(self.goals) + 1)
        ):
            raise ValueError("Amaç öncelikleri liste sırasıyla 1'den başlamalıdır.")
        if (
            self.image_analysis is not None or self.ml_prediction is not None
        ) and not self.demo_mode:
            raise ValueError(
                "Doğrudan gönderilen ML/CV verisi yalnız açıkça etiketlenmiş "
                "demo_mode=true isteğinde kullanılabilir."
            )
        return self


class CampaignRecommendationRead(SQLModel):
    """Public campaign result; internal engine/catalog fields are forbidden."""

    model_config = ConfigDict(extra="forbid")

    campaign_id: UUID | None = None
    demo_mode: bool
    analysis_mode: AnalysisMode
    analysis_run_id: UUID
    analysis_sources: dict[str, str]
    selected_decision_rank: int | None = None
    selected_recommendation: dict[str, Any] | None = None
    main_recommendation_metrics: dict[str, Any] | None = None
    mode: str
    status: str
    applicable: bool
    effective_settings: dict[str, Any]
    system_recommendation: dict[str, Any] | None
    alternative_recommendations: list[dict[str, Any]]
    final_decision: dict[str, Any] | None
    decision_score: float | None
    estimated_additional_revenue: float | None
    warnings: list[str]


class CampaignOverrideCreate(CampaignManualDiscountInput):
    """A deliberate owner/editor decision made after the system recommendation."""


class CampaignRecommendationSelection(SQLModel):
    model_config = ConfigDict(extra="forbid")

    selection: CampaignSelectionType
    alternative_rank: int | None = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def validate_selection(self) -> CampaignRecommendationSelection:
        if self.selection in {
            CampaignSelectionType.MAIN,
            CampaignSelectionType.USER_OVERRIDE,
        }:
            if self.alternative_rank is not None:
                raise ValueError(
                    "Ana öneri veya kullanıcı kararında alternatif sırası gönderilmemelidir."
                )
        elif self.alternative_rank is None:
            raise ValueError("Alternatif seçiminde alternatif sırası zorunludur.")
        return self


class CampaignRead(SQLModel):
    id: UUID
    product_id: UUID
    product_name: str
    status: str
    discount_type: str | None
    discount_value: Decimal | None
    discounted_price: Decimal | None
    owner_override: bool
    public_code: str | None
    published_at: datetime | None
    qr_view_count: int
    redemption_count: int
    sold_quantity: int
    realized_revenue: Decimal
    performance_notes: str | None
    goals: list[dict[str, Any]]
    decision_details: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class CampaignTexts(SQLModel):
    instagram: str
    whatsapp: str
    web: str


class CampaignPublicationRead(SQLModel):
    campaign_id: UUID
    status: str
    public_code: str
    public_link: str
    qr_image_url: str
    texts: CampaignTexts
    published_at: datetime
    qr_view_count: int
    redemption_count: int


class PublicCouponRead(SQLModel):
    public_code: str
    business_name: str
    product_name: str
    status: str
    is_redeemable: bool
    discount_type: str
    discount_value: Decimal
    discount_amount: Decimal
    discount_percentage: Decimal
    original_price: Decimal
    discounted_price: Decimal
    campaign_start: datetime | None
    campaign_end: datetime | None
    public_link: str
    qr_image_url: str


class PublicCouponViewRead(SQLModel):
    counted: bool = True


class CouponRedemptionChange(SQLModel):
    action: RedemptionAction


class CampaignPerformanceUpdate(SQLModel):
    sold_quantity: int = Field(ge=0, le=MAX_QUANTITY)
    realized_revenue: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class CampaignPerformanceRead(SQLModel):
    campaign_id: UUID
    qr_view_count: int
    redemption_count: int
    sold_quantity: int
    realized_revenue: Decimal
    estimated_additional_revenue: Decimal | None
    performance_notes: str | None
    updated_at: datetime
