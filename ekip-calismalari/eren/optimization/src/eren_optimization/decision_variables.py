"""Decision variables used by the rule-based campaign engine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from math import isfinite
from typing import Any, TypeVar

_EnumType = TypeVar("_EnumType", bound=Enum)


def _coerce_enum(enum_type: type[_EnumType], value: Any, field: str) -> _EnumType:
    """Accept JSON enum strings while rejecting unknown values explicitly."""

    if isinstance(value, enum_type):
        return value
    try:
        return enum_type(value)
    except (TypeError, ValueError) as exc:
        allowed = ", ".join(repr(item.value) for item in enum_type)
        raise ValueError(f"{field} must be one of: {allowed}") from exc


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{field} must be a finite number")
    try:
        converted = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not isfinite(converted):
        raise ValueError(f"{field} must be a finite number")
    return converted


def _validate_percentage(value: Any, field: str, minimum: float) -> None:
    converted = _finite_number(value, field)
    if not minimum <= converted <= 100:
        raise ValueError(f"{field} must be between {minimum:g} and 100")


class CampaignGoal(str, Enum):
    MAXIMIZE_PROFIT = "maximize_profit"
    CLEAR_STOCK = "clear_stock"
    INCREASE_SALES = "increase_sales"
    BALANCED = "balanced"


class DiscountType(str, Enum):
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"


class DiscountSource(str, Enum):
    SYSTEM = "system"
    USER_OVERRIDE = "user_override"


@dataclass(frozen=True)
class CampaignGoalPriority:
    goal: CampaignGoal
    priority: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "goal", _coerce_enum(CampaignGoal, self.goal, "goal"))
        if (
            isinstance(self.priority, bool)
            or not isinstance(self.priority, int)
            or not 1 <= self.priority <= 4
        ):
            raise ValueError("priority must be an integer between 1 and 4")


@dataclass(frozen=True)
class BusinessSettings:
    """General settings used when a product-specific value is not selected."""

    default_profit_target_percentage: float = 0
    max_automatic_discount_percentage: float = 30

    def __post_init__(self) -> None:
        _validate_percentage(
            self.default_profit_target_percentage,
            "default_profit_target_percentage",
            -50,
        )
        _validate_percentage(
            self.max_automatic_discount_percentage,
            "max_automatic_discount_percentage",
            0,
        )


@dataclass(frozen=True)
class ProductCampaignSettings:
    """Optional product-level overrides and campaign priorities."""

    profit_target_percentage: float | None = None
    max_automatic_discount_percentage: float | None = None
    goals: tuple[CampaignGoalPriority, ...] = (
        CampaignGoalPriority(CampaignGoal.BALANCED, 1),
    )

    def __post_init__(self) -> None:
        if self.profit_target_percentage is not None:
            _validate_percentage(
                self.profit_target_percentage, "profit_target_percentage", -50
            )
        if self.max_automatic_discount_percentage is not None:
            _validate_percentage(
                self.max_automatic_discount_percentage,
                "max_automatic_discount_percentage",
                0,
            )
        object.__setattr__(self, "goals", _coerce_goals(self.goals))


@dataclass(frozen=True)
class EffectiveCampaignSettings:
    profit_target_percentage: float
    max_automatic_discount_percentage: float
    goals: tuple[CampaignGoalPriority, ...]

    def __post_init__(self) -> None:
        _validate_percentage(
            self.profit_target_percentage, "profit_target_percentage", -50
        )
        _validate_percentage(
            self.max_automatic_discount_percentage,
            "max_automatic_discount_percentage",
            0,
        )
        object.__setattr__(self, "goals", _coerce_goals(self.goals))


@dataclass(frozen=True)
class DiscountCandidate:
    discount_type: DiscountType
    value: float
    source: DiscountSource = DiscountSource.SYSTEM

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "discount_type",
            _coerce_enum(DiscountType, self.discount_type, "discount_type"),
        )
        object.__setattr__(
            self, "source", _coerce_enum(DiscountSource, self.source, "source")
        )


def _coerce_goals(values: Any) -> tuple[CampaignGoalPriority, ...]:
    if isinstance(values, (str, bytes)):
        raise TypeError("goals must be a sequence of campaign goal priorities")
    try:
        raw_values = tuple(values)
    except TypeError as exc:
        raise TypeError("goals must be a sequence of campaign goal priorities") from exc

    goals: list[CampaignGoalPriority] = []
    for value in raw_values:
        if isinstance(value, CampaignGoalPriority):
            goals.append(value)
        elif isinstance(value, Mapping):
            goals.append(CampaignGoalPriority(**value))
        else:
            raise TypeError("each goal must be CampaignGoalPriority or a mapping")
    if not goals or len(goals) > 4:
        raise ValueError("goals must contain between 1 and 4 items")
    if len({goal.goal for goal in goals}) != len(goals):
        raise ValueError("goals must be unique")
    if tuple(goal.priority for goal in goals) != tuple(range(1, len(goals) + 1)):
        raise ValueError("goal priorities must follow list order starting at 1")
    return tuple(goals)


def resolve_campaign_settings(
    business: BusinessSettings,
    product: ProductCampaignSettings,
) -> EffectiveCampaignSettings:
    """Apply product overrides, falling back to the general business settings."""

    profit_target = (
        product.profit_target_percentage
        if product.profit_target_percentage is not None
        else business.default_profit_target_percentage
    )
    max_discount = (
        product.max_automatic_discount_percentage
        if product.max_automatic_discount_percentage is not None
        else business.max_automatic_discount_percentage
    )
    return EffectiveCampaignSettings(
        profit_target_percentage=profit_target,
        max_automatic_discount_percentage=max_discount,
        goals=product.goals,
    )

