"""Week 2 financial and override constraints.

These functions evaluate a supplied discount candidate. They do not choose a
discount or create a campaign recommendation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any

from .decision_variables import (
    DiscountCandidate,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
)
from .models import Product

MONEY_QUANTUM = Decimal("0.01")
MONEY_MAX = Decimal("9999999999.99")


@dataclass(frozen=True)
class ConstraintEvaluation:
    can_apply: bool
    respects_system_limits: bool
    manual_override: bool
    discount_amount: float
    discount_percentage: float
    sale_price: float
    unit_profit: float
    profit_percentage_on_cost: float | None
    minimum_acceptable_price: float
    warnings: tuple[str, ...]
    blocking_reasons: tuple[str, ...]


def _as_finite_decimal(value: Any) -> Decimal | None:
    """Convert supported numeric input without overflowing through ``float``."""

    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        converted = Decimal(str(value))
    except (InvalidOperation, OverflowError, ValueError):
        return None
    return converted if converted.is_finite() else None


def _has_cent_precision(value: Decimal) -> bool:
    try:
        return value == value.quantize(MONEY_QUANTUM)
    except InvalidOperation:
        return False


def _money(value: Decimal) -> Decimal:
    # 28 digits are enough for all calculations derived from 12-digit money
    # fields, but the local context also keeps this helper independent from a
    # caller that may have lowered the global Decimal precision.
    with localcontext() as context:
        context.prec = 32
        return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _rounded_number(value: Decimal) -> float:
    with localcontext() as context:
        context.prec = 32
        return float(value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP))


def evaluate_discount_candidate(
    product: Product,
    settings: EffectiveCampaignSettings,
    candidate: DiscountCandidate,
) -> ConstraintEvaluation:
    """Calculate the effect of a user- or system-supplied discount.

    Malformed, non-finite, over-precision, and oversized money inputs produce a
    blocked result rather than leaking a ``Decimal`` exception to the caller.
    """

    blocking: list[str] = []
    policy_warnings: list[str] = []

    raw_price = _as_finite_decimal(product.price)
    raw_cost = _as_finite_decimal(product.cost)
    raw_value = _as_finite_decimal(candidate.value)
    raw_profit_target = _as_finite_decimal(settings.profit_target_percentage)
    raw_max_discount = _as_finite_decimal(
        settings.max_automatic_discount_percentage
    )

    price_valid = raw_price is not None
    if not price_valid:
        blocking.append("Ürün fiyatı sonlu bir sayı olmalıdır.")
    elif raw_price <= 0:
        blocking.append("Ürün fiyatı sıfırdan büyük olmalıdır.")
        price_valid = False
    elif raw_price > MONEY_MAX:
        blocking.append("Ürün fiyatı en fazla 9.999.999.999,99 TL olabilir.")
        price_valid = False
    elif not _has_cent_precision(raw_price):
        blocking.append("Ürün fiyatı en fazla iki ondalık basamak içerebilir.")
        price_valid = False

    cost_valid = raw_cost is not None
    if not cost_valid:
        blocking.append("Ürün maliyeti sonlu bir sayı olmalıdır.")
    elif raw_cost < 0:
        blocking.append("Ürün maliyeti negatif olamaz.")
        cost_valid = False
    elif raw_cost > MONEY_MAX:
        blocking.append("Ürün maliyeti en fazla 9.999.999.999,99 TL olabilir.")
        cost_valid = False
    elif not _has_cent_precision(raw_cost):
        blocking.append("Ürün maliyeti en fazla iki ondalık basamak içerebilir.")
        cost_valid = False

    value_valid = raw_value is not None
    if not value_valid:
        blocking.append("İndirim değeri sonlu bir sayı olmalıdır.")
    elif raw_value < 0:
        blocking.append("İndirim değeri negatif olamaz.")
        value_valid = False

    price = (
        _money(raw_price) if price_valid and raw_price is not None else Decimal(0)
    )
    cost = _money(raw_cost) if cost_valid and raw_cost is not None else Decimal(0)
    value = raw_value if value_valid and raw_value is not None else Decimal(0)

    candidate_calculable = price_valid and value_valid
    if candidate.discount_type is DiscountType.PERCENTAGE:
        if value_valid and value != value.to_integral_value():
            blocking.append("Yüzdelik indirim tam sayı olmalıdır.")
            candidate_calculable = False
        if value_valid and value > 100:
            blocking.append("Yüzdelik indirim 100'ü aşamaz.")
            candidate_calculable = False

        if candidate_calculable:
            # Round one monetary side and derive the other from the product
            # price. This guarantees price == sale_price + discount_amount.
            sale_price = _money(price * (Decimal(100) - value) / Decimal(100))
            discount_amount = price - sale_price
            discount_percentage = value
        else:
            sale_price = price
            discount_amount = Decimal(0)
            discount_percentage = value if value_valid else Decimal(0)
    else:
        if value_valid and value > MONEY_MAX:
            blocking.append("Sabit indirim en fazla 9.999.999.999,99 TL olabilir.")
            candidate_calculable = False
        elif value_valid and not _has_cent_precision(value):
            blocking.append("Sabit indirim en fazla iki ondalık basamak içerebilir.")
            candidate_calculable = False
        if price_valid and value_valid and value > price:
            blocking.append("Sabit indirim ürün fiyatını aşamaz.")
            candidate_calculable = False

        if candidate_calculable:
            discount_amount = _money(value)
            sale_price = price - discount_amount
            discount_percentage = (
                discount_amount / price * Decimal(100)
                if price > 0
                else Decimal(0)
            )
        else:
            sale_price = price
            discount_amount = Decimal(0)
            discount_percentage = Decimal(0)

    unit_profit = sale_price - cost
    profit_percentage = unit_profit / cost * Decimal(100) if cost > 0 else None

    settings_valid = True
    if raw_profit_target is None or not -50 <= raw_profit_target <= 100:
        blocking.append("Kâr hedefi -50 ile 100 arasında sonlu bir sayı olmalıdır.")
        settings_valid = False
        profit_target = Decimal(0)
    else:
        profit_target = raw_profit_target
    if raw_max_discount is None or not 0 <= raw_max_discount <= 100:
        blocking.append(
            "Otomatik indirim sınırı 0 ile 100 arasında sonlu bir sayı olmalıdır."
        )
        settings_valid = False
        max_discount = Decimal(0)
    else:
        max_discount = raw_max_discount

    minimum_price = _money(
        cost * (Decimal(1) + profit_target / Decimal(100))
    )

    if candidate_calculable and settings_valid:
        if discount_percentage > max_discount:
            policy_warnings.append("İndirim otomatik indirim üst sınırını aşıyor.")
        if cost_valid and sale_price < minimum_price:
            policy_warnings.append("İndirim seçilen kâr hedefinin altına düşüyor.")

    is_override = candidate.source is DiscountSource.USER_OVERRIDE
    respects_system_limits = not policy_warnings and not blocking
    can_apply = not blocking and (respects_system_limits or is_override)

    return ConstraintEvaluation(
        can_apply=can_apply,
        respects_system_limits=respects_system_limits,
        manual_override=is_override,
        discount_amount=float(discount_amount),
        discount_percentage=_rounded_number(discount_percentage),
        sale_price=float(sale_price),
        unit_profit=float(unit_profit),
        profit_percentage_on_cost=(
            _rounded_number(profit_percentage)
            if profit_percentage is not None
            else None
        ),
        minimum_acceptable_price=float(minimum_price),
        warnings=tuple(policy_warnings if is_override else ()),
        blocking_reasons=tuple(blocking + ([] if is_override else policy_warnings)),
    )
