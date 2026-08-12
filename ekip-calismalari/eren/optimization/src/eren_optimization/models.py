"""Domain models shared by campaign decision components."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from .decision_variables import (
    CampaignGoal,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
    _coerce_enum,
)

MAX_ESTIMATED_ADDITIONAL_REVENUE = 9_999_999_999_990_000.0


@dataclass(frozen=True)
class Product:
    name: str
    category: str
    price: float
    cost: float
    stock: int


@dataclass(frozen=True)
class ImageAnalysis:
    photo_quality_score: float
    light_score: float
    sharpness_score: float
    background_score: float
    product_visibility_score: float
    framing_score: float | None = None


@dataclass(frozen=True)
class CampaignCandidatePrediction:
    """ML score for one synthetic/generic date, time, and channel option."""

    campaign_start: str
    campaign_end: str
    share_time: str
    platform: str
    predicted_success_probability: float
    expected_sales: float | None = None


@dataclass(frozen=True)
class MLPrediction:
    sales_potential: str
    stock_risk: str
    campaign_success_probability: float
    baseline_expected_sales: float | None = None
    campaign_expected_sales: float | None = None
    suggested_goal: CampaignGoal | None = None
    suggested_goal_confidence: float | None = None
    campaign_candidates: tuple[CampaignCandidatePrediction, ...] | None = None

    def __post_init__(self) -> None:
        if self.suggested_goal is not None:
            object.__setattr__(
                self,
                "suggested_goal",
                _coerce_enum(CampaignGoal, self.suggested_goal, "suggested_goal"),
            )
        if (self.suggested_goal is None) != (
            self.suggested_goal_confidence is None
        ):
            raise ValueError(
                "suggested_goal and suggested_goal_confidence must both be null or set"
            )
        if self.campaign_candidates is not None:
            candidates: list[CampaignCandidatePrediction] = []
            for value in self.campaign_candidates:
                if isinstance(value, CampaignCandidatePrediction):
                    candidates.append(value)
                elif isinstance(value, Mapping):
                    candidates.append(CampaignCandidatePrediction(**value))
                else:
                    raise TypeError(
                        "campaign_candidates must contain predictions or mappings"
                    )
            object.__setattr__(self, "campaign_candidates", tuple(candidates))


@dataclass(frozen=True)
class DiscountBreakdown:
    """One discount expressed in its main type and both equivalent forms."""

    discount_type: DiscountType
    value: float
    amount: float
    percentage: float

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "discount_type",
            _coerce_enum(DiscountType, self.discount_type, "discount_type"),
        )


@dataclass(frozen=True)
class CampaignDecision:
    """A system recommendation or the owner's final overridden decision."""

    source: DiscountSource
    can_apply: bool
    discount: DiscountBreakdown
    discounted_price: float
    unit_gross_profit: float
    profit_percentage_on_cost: float | None
    campaign_start: str | None
    campaign_end: str | None
    share_time: str | None
    platform: str | None
    reasons: tuple[str, ...]
    warnings: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "source", _coerce_enum(DiscountSource, self.source, "source")
        )
        if isinstance(self.discount, Mapping):
            object.__setattr__(self, "discount", DiscountBreakdown(**self.discount))
        object.__setattr__(self, "reasons", tuple(self.reasons))
        object.__setattr__(self, "warnings", tuple(self.warnings))


@dataclass(frozen=True)
class CampaignAlternative:
    """One ranked system alternative shown after the main recommendation."""

    rank: int
    decision: CampaignDecision
    decision_score: float
    estimated_additional_revenue: float

    def __post_init__(self) -> None:
        if isinstance(self.decision, Mapping):
            object.__setattr__(self, "decision", CampaignDecision(**self.decision))
        if self.rank not in {2, 3}:
            raise ValueError("alternative rank must be 2 or 3")
        if self.decision.source is not DiscountSource.SYSTEM:
            raise ValueError("alternative decisions must come from the system")
        if not self.decision.can_apply:
            raise ValueError("alternative decisions must be applicable")
        if not 0 <= self.decision_score <= 100:
            raise ValueError("alternative decision_score must be between 0 and 100")
        if not 0 <= self.estimated_additional_revenue <= MAX_ESTIMATED_ADDITIONAL_REVENUE:
            raise ValueError("alternative revenue is outside the supported range")
        _validate_ready_decision(self.decision)


@dataclass(frozen=True)
class CampaignRecommendation:
    """A main campaign decision, optional owner override, and alternatives."""

    mode: str
    status: str
    applicable: bool
    effective_settings: EffectiveCampaignSettings
    system_recommendation: CampaignDecision | None
    final_decision: CampaignDecision | None
    decision_score: float | None
    estimated_additional_revenue: float | None
    warnings: tuple[str, ...]
    alternative_recommendations: tuple[CampaignAlternative, ...] = ()

    def __post_init__(self) -> None:
        """Keep domain states consistent with the public output contract."""

        if isinstance(self.effective_settings, Mapping):
            object.__setattr__(
                self,
                "effective_settings",
                EffectiveCampaignSettings(**self.effective_settings),
            )
        if isinstance(self.system_recommendation, Mapping):
            object.__setattr__(
                self,
                "system_recommendation",
                CampaignDecision(**self.system_recommendation),
            )
        if isinstance(self.final_decision, Mapping):
            object.__setattr__(
                self,
                "final_decision",
                CampaignDecision(**self.final_decision),
            )
        object.__setattr__(self, "warnings", tuple(self.warnings))
        alternatives: list[CampaignAlternative] = []
        for value in self.alternative_recommendations:
            if isinstance(value, CampaignAlternative):
                alternatives.append(value)
            elif isinstance(value, Mapping):
                alternatives.append(CampaignAlternative(**value))
            else:
                raise TypeError(
                    "alternative_recommendations must contain alternatives or mappings"
                )
        object.__setattr__(self, "alternative_recommendations", tuple(alternatives))
        if len(alternatives) > 2:
            raise ValueError("at most two alternative recommendations are allowed")
        if tuple(item.rank for item in alternatives) != tuple(
            range(2, len(alternatives) + 2)
        ):
            raise ValueError("alternative ranks must start at 2 and be consecutive")
        if (
            self.estimated_additional_revenue is not None
            and not 0
            <= self.estimated_additional_revenue
            <= MAX_ESTIMATED_ADDITIONAL_REVENUE
        ):
            raise ValueError("estimated revenue is outside the supported range")

        if (
            self.system_recommendation is not None
            and self.system_recommendation.source is not DiscountSource.SYSTEM
        ):
            raise ValueError("system_recommendation source must be system")

        if self.mode not in {"ready", "preview"}:
            raise ValueError("mode must be ready or preview")
        if self.mode == "preview":
            if self.status != "preview" or self.applicable:
                raise ValueError("preview recommendations cannot be applicable")
            if (
                self.system_recommendation is not None
                or self.final_decision is not None
            ):
                raise ValueError("preview recommendations cannot contain decisions")
            if self.alternative_recommendations:
                raise ValueError("preview recommendations cannot contain alternatives")
            if (
                self.decision_score is not None
                or self.estimated_additional_revenue is not None
            ):
                raise ValueError("preview recommendations cannot contain final metrics")
            return

        if self.status == "recommended":
            if not self.applicable:
                raise ValueError("recommended results must be applicable")
            if self.system_recommendation is None or self.final_decision is None:
                raise ValueError("recommended results must contain both decisions")
            if not self.final_decision.can_apply:
                raise ValueError("the final recommended decision must be applicable")
            if self.decision_score is None or self.estimated_additional_revenue is None:
                raise ValueError("recommended results must contain final metrics")
            _validate_ready_decision(self.system_recommendation)
            _validate_ready_decision(self.final_decision)
        elif self.status == "not_recommended":
            if self.applicable or self.final_decision is not None:
                raise ValueError("not-recommended results cannot have a final decision")
            if self.system_recommendation is None:
                raise ValueError("not-recommended results require a system evaluation")
            if self.system_recommendation.can_apply:
                raise ValueError("not-recommended system evaluation must be blocked")
            if self.decision_score is None:
                raise ValueError("not-recommended results require a decision score")
            if self.estimated_additional_revenue is not None:
                raise ValueError(
                    "not-recommended results cannot estimate additional revenue"
                )
            if self.alternative_recommendations:
                raise ValueError(
                    "not-recommended results cannot contain alternatives"
                )
            _validate_ready_decision(self.system_recommendation)
        else:
            raise ValueError(
                "ready recommendation status must be recommended or not_recommended"
            )

    def to_dict(self) -> dict[str, Any]:
        return _json_compatible(asdict(self))


def _json_compatible(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {key: _json_compatible(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_json_compatible(item) for item in value]
    if isinstance(value, list):
        return [_json_compatible(item) for item in value]
    return value


def _validate_ready_decision(decision: CampaignDecision) -> None:
    if any(
        value is None
        for value in (
            decision.campaign_start,
            decision.campaign_end,
            decision.share_time,
            decision.platform,
        )
    ):
        raise ValueError("ready decisions require campaign date, time, and platform")
    if not isinstance(decision.platform, str) or not decision.platform.strip():
        raise ValueError("ready decision platform cannot be blank")
