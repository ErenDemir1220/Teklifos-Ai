"""Explainable rule-based campaign recommendation engine.

The engine keeps the owner's ordered goals authoritative. ML output contributes
time, channel, and success scores, but never replaces the user's priorities.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from .constraints import ConstraintEvaluation, evaluate_discount_candidate
from .decision_variables import (
    BusinessSettings,
    CampaignGoal,
    DiscountCandidate,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
    ProductCampaignSettings,
    resolve_campaign_settings,
)
from .models import (
    CampaignAlternative,
    CampaignCandidatePrediction,
    CampaignDecision,
    CampaignRecommendation,
    DiscountBreakdown,
    ImageAnalysis,
    MLPrediction,
    Product,
)
from .validation import ValidationIssue, validate_campaign_payload

_COMMON_FIXED_DISCOUNTS = (5, 10, 20, 25, 50, 75, 100, 150, 200)
_GOAL_LABELS = {
    CampaignGoal.MAXIMIZE_PROFIT: "kârı artırmak",
    CampaignGoal.CLEAR_STOCK: "stok eritmek",
    CampaignGoal.INCREASE_SALES: "satışı artırmak",
    CampaignGoal.BALANCED: "dengeli ilerlemek",
}


class CampaignInputError(ValueError):
    """Raised when critical input errors prevent even a safe preview."""

    def __init__(self, issues: tuple[ValidationIssue, ...]) -> None:
        self.issues = issues
        details = "; ".join(f"{issue.field}: {issue.message}" for issue in issues)
        super().__init__(details or "Kampanya girdisi geçersiz.")


@dataclass(frozen=True)
class _ScoredOption:
    decision: CampaignDecision
    score: float
    estimated_additional_revenue: float


def generate_campaign_recommendation(
    payload: Mapping[str, Any],
) -> CampaignRecommendation:
    """Return a primary recommendation and up to two ranked alternatives."""

    report = validate_campaign_payload(payload)
    if report.mode == "invalid":
        raise CampaignInputError(report.errors)

    settings = _effective_settings(payload)
    report_warnings = tuple(issue.message for issue in report.warnings)
    if report.mode == "preview":
        return CampaignRecommendation(
            mode="preview",
            status="preview",
            applicable=False,
            effective_settings=settings,
            system_recommendation=None,
            final_decision=None,
            decision_score=None,
            estimated_additional_revenue=None,
            warnings=report_warnings,
            alternative_recommendations=(),
        )

    product = Product(**payload["product"])
    image = ImageAnalysis(**payload["image_analysis"])
    ml = MLPrediction(**payload["ml_prediction"])
    schedules = tuple(ml.campaign_candidates or ())
    best_schedule = max(
        schedules,
        key=lambda item: (
            item.predicted_success_probability,
            item.expected_sales if item.expected_sales is not None else -1,
        ),
    )

    if product.stock == 0:
        blocked = _blocked_decision(
            product,
            settings,
            best_schedule,
            "Üründe stok bulunmadığı için kampanya önerilmedi.",
        )
        return _not_recommended(settings, blocked, report_warnings)

    scored: list[_ScoredOption] = []
    for discount in _generate_discount_candidates(product, settings):
        evaluation = evaluate_discount_candidate(product, settings, discount)
        if not evaluation.can_apply:
            continue
        for schedule in schedules:
            scored.append(
                _build_scored_option(
                    product,
                    settings,
                    image,
                    ml,
                    schedule,
                    discount,
                    evaluation,
                )
            )

    scored.sort(
        key=lambda option: (
            option.score,
            option.estimated_additional_revenue,
            option.decision.discount.percentage,
        ),
        reverse=True,
    )
    manual = payload["campaign_request"].get("manual_discount")

    if not scored:
        blocked = _blocked_decision(
            product,
            settings,
            best_schedule,
            "Hiçbir otomatik indirim adayı seçilen kâr hedefini koruyamadı.",
        )
        if manual is None:
            return _not_recommended(settings, blocked, report_warnings)
        manual_option = _manual_option(
            product, settings, image, ml, best_schedule, manual
        )
        if manual_option is None:
            return _not_recommended(
                settings,
                blocked,
                report_warnings
                + ("Manuel indirim temel fiyat kurallarını ihlal ettiği için uygulanamadı.",),
            )
        return CampaignRecommendation(
            mode="ready",
            status="recommended",
            applicable=True,
            effective_settings=settings,
            system_recommendation=blocked,
            final_decision=manual_option.decision,
            decision_score=manual_option.score,
            estimated_additional_revenue=manual_option.estimated_additional_revenue,
            warnings=report_warnings
            + ("Kullanıcı, sistem sınırını bilinçli olarak geçersiz kıldı.",)
            + manual_option.decision.warnings,
            alternative_recommendations=(),
        )

    primary = scored[0]
    alternatives = _select_diverse_alternatives(scored[1:], primary, limit=2)
    final_option = primary
    warnings = list(report_warnings)
    if manual is not None:
        manual_option = _manual_option(
            product, settings, image, ml, best_schedule, manual
        )
        if manual_option is None:
            warnings.append(
                "Manuel indirim temel fiyat kurallarını ihlal ettiği için uygulanamadı; ana öneri korundu."
            )
        else:
            final_option = manual_option
            warnings.append("Kullanıcı, sistem önerisini manuel olarak değiştirdi.")
            warnings.extend(manual_option.decision.warnings)

    return CampaignRecommendation(
        mode="ready",
        status="recommended",
        applicable=True,
        effective_settings=settings,
        system_recommendation=primary.decision,
        final_decision=final_option.decision,
        decision_score=final_option.score,
        estimated_additional_revenue=final_option.estimated_additional_revenue,
        warnings=tuple(dict.fromkeys(warnings)),
        alternative_recommendations=tuple(
            CampaignAlternative(
                rank=index + 2,
                decision=option.decision,
                decision_score=option.score,
                estimated_additional_revenue=option.estimated_additional_revenue,
            )
            for index, option in enumerate(alternatives)
        ),
    )


def _effective_settings(payload: Mapping[str, Any]) -> EffectiveCampaignSettings:
    request = payload["campaign_request"]
    return resolve_campaign_settings(
        BusinessSettings(**payload["business_settings"]),
        ProductCampaignSettings(
            profit_target_percentage=request["product_profit_target_percentage"],
            max_automatic_discount_percentage=request[
                "product_max_automatic_discount_percentage"
            ],
            goals=tuple(request["goals"]),
        ),
    )


def _generate_discount_candidates(
    product: Product,
    settings: EffectiveCampaignSettings,
) -> tuple[DiscountCandidate, ...]:
    maximum = max(0, min(100, int(settings.max_automatic_discount_percentage)))
    percentage_values = {0, maximum}
    percentage_values.update(range(5, maximum + 1, 5))
    candidates = [
        DiscountCandidate(DiscountType.PERCENTAGE, value, DiscountSource.SYSTEM)
        for value in sorted(percentage_values)
    ]

    fixed_values = set(_COMMON_FIXED_DISCOUNTS)
    if maximum > 0:
        fixed_values.add(round(product.price * maximum / 100, 2))
    for amount in sorted(fixed_values):
        if amount <= 0 or amount > product.price:
            continue
        percentage = amount / product.price * 100
        if percentage <= settings.max_automatic_discount_percentage:
            candidates.append(
                DiscountCandidate(
                    DiscountType.FIXED_AMOUNT,
                    amount,
                    DiscountSource.SYSTEM,
                )
            )
    return tuple(candidates)


def _build_scored_option(
    product: Product,
    settings: EffectiveCampaignSettings,
    image: ImageAnalysis,
    ml: MLPrediction,
    schedule: CampaignCandidatePrediction,
    discount: DiscountCandidate,
    evaluation: ConstraintEvaluation,
) -> _ScoredOption:
    score = _score_option(product, settings, image, ml, schedule, evaluation)
    reasons = _decision_reasons(settings, ml, schedule, evaluation, discount)
    image_average = _image_average(image)
    warnings = (
        ("Ürün görseli zayıf; kampanya öncesinde yeni görsel önerilir.",)
        if image_average < 50
        else ()
    )
    decision = CampaignDecision(
        source=discount.source,
        can_apply=evaluation.can_apply,
        discount=DiscountBreakdown(
            discount_type=discount.discount_type,
            value=discount.value,
            amount=evaluation.discount_amount,
            percentage=evaluation.discount_percentage,
        ),
        discounted_price=evaluation.sale_price,
        unit_gross_profit=evaluation.unit_profit,
        profit_percentage_on_cost=evaluation.profit_percentage_on_cost,
        campaign_start=schedule.campaign_start,
        campaign_end=schedule.campaign_end,
        share_time=schedule.share_time,
        platform=schedule.platform,
        reasons=reasons,
        warnings=tuple(dict.fromkeys(evaluation.warnings + warnings)),
    )
    return _ScoredOption(
        decision=decision,
        score=score,
        estimated_additional_revenue=_additional_revenue(
            product, ml, schedule, evaluation.sale_price
        ),
    )


def _manual_option(
    product: Product,
    settings: EffectiveCampaignSettings,
    image: ImageAnalysis,
    ml: MLPrediction,
    schedule: CampaignCandidatePrediction,
    manual: Mapping[str, Any],
) -> _ScoredOption | None:
    discount = DiscountCandidate(
        discount_type=manual["discount_type"],
        value=manual["value"],
        source=DiscountSource.USER_OVERRIDE,
    )
    evaluation = evaluate_discount_candidate(product, settings, discount)
    if not evaluation.can_apply:
        return None
    return _build_scored_option(
        product, settings, image, ml, schedule, discount, evaluation
    )


def _score_option(
    product: Product,
    settings: EffectiveCampaignSettings,
    image: ImageAnalysis,
    ml: MLPrediction,
    schedule: CampaignCandidatePrediction,
    evaluation: ConstraintEvaluation,
) -> float:
    max_discount = settings.max_automatic_discount_percentage
    discount_intensity = (
        min(100, evaluation.discount_percentage / max_discount * 100)
        if max_discount > 0
        else 0
    )
    original_profit = product.price - product.cost
    profit_retention = (
        max(0, min(100, evaluation.unit_profit / original_profit * 100))
        if original_profit > 0
        else (100 if evaluation.unit_profit >= 0 else 0)
    )
    schedule_score = schedule.predicted_success_probability * 100
    stock_risk = _text_level_score(ml.stock_risk)

    goal_scores = {
        CampaignGoal.MAXIMIZE_PROFIT: profit_retention,
        CampaignGoal.CLEAR_STOCK: 0.75 * discount_intensity + 0.25 * stock_risk,
        CampaignGoal.INCREASE_SALES: 0.60 * discount_intensity
        + 0.40 * schedule_score,
        CampaignGoal.BALANCED: 0.45 * profit_retention
        + 0.35 * discount_intensity
        + 0.20 * schedule_score,
    }
    weights = list(range(len(settings.goals), 0, -1))
    weighted_goal = sum(
        goal_scores[item.goal] * weight
        for item, weight in zip(settings.goals, weights, strict=True)
    ) / sum(weights)
    alignment_bonus = 0.0
    if ml.suggested_goal is settings.goals[0].goal:
        alignment_bonus = 3 * float(ml.suggested_goal_confidence or 0)

    total = (
        0.55 * weighted_goal
        + 0.30 * schedule_score
        + 0.10 * _image_average(image)
        + 0.05 * (ml.campaign_success_probability * 100)
        + alignment_bonus
    )
    return round(max(0, min(100, total)), 2)


def _decision_reasons(
    settings: EffectiveCampaignSettings,
    ml: MLPrediction,
    schedule: CampaignCandidatePrediction,
    evaluation: ConstraintEvaluation,
    discount: DiscountCandidate,
) -> tuple[str, ...]:
    primary_goal = settings.goals[0].goal
    if discount.discount_type is DiscountType.PERCENTAGE:
        discount_label = f"%{discount.value:g}"
    else:
        discount_label = f"{discount.value:.2f} TL"
    policy_reason = (
        "İndirim, otomatik sınırı ve seçilen kâr hedefini koruyor."
        if evaluation.respects_system_limits
        else (
            "Bu manuel karar, işletme sahibinin onayıyla otomatik politika "
            "sınırlarını geçersiz kılıyor."
        )
    )
    reasons = [
        f"Birincil amaç {_GOAL_LABELS[primary_goal]}; {discount_label} indirim bu önceliği destekliyor.",
        policy_reason,
        f"{schedule.platform} adayı ML tarafından %{schedule.predicted_success_probability * 100:.0f} başarı olasılığıyla skorlandı.",
    ]
    if ml.suggested_goal is primary_goal:
        reasons.append(
            f"ML amaç önerisi kullanıcı önceliğini %{(ml.suggested_goal_confidence or 0) * 100:.0f} güvenle destekliyor."
        )
    return tuple(reasons)


def _select_diverse_alternatives(
    candidates: list[_ScoredOption],
    primary: _ScoredOption,
    *,
    limit: int,
) -> list[_ScoredOption]:
    selected: list[_ScoredOption] = []
    used_prices = {round(primary.decision.discounted_price, 2)}
    for option in candidates:
        price = round(option.decision.discounted_price, 2)
        if price in used_prices:
            continue
        selected.append(option)
        used_prices.add(price)
        if len(selected) == limit:
            return selected
    return selected


def _additional_revenue(
    product: Product,
    ml: MLPrediction,
    schedule: CampaignCandidatePrediction,
    sale_price: float,
) -> float:
    baseline = ml.baseline_expected_sales
    expected = (
        schedule.expected_sales
        if schedule.expected_sales is not None
        else ml.campaign_expected_sales
    )
    if baseline is None or expected is None:
        return 0.0
    additional_units = max(0.0, min(float(product.stock), expected) - baseline)
    with localcontext() as context:
        context.prec = 32
        estimate = (
            Decimal(str(additional_units)) * Decimal(str(sale_price))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(estimate)


def _blocked_decision(
    product: Product,
    settings: EffectiveCampaignSettings,
    schedule: CampaignCandidatePrediction,
    reason: str,
) -> CampaignDecision:
    discount = DiscountCandidate(
        DiscountType.PERCENTAGE, 0, DiscountSource.SYSTEM
    )
    evaluation = evaluate_discount_candidate(product, settings, discount)
    return CampaignDecision(
        source=DiscountSource.SYSTEM,
        can_apply=False,
        discount=DiscountBreakdown(
            discount_type=discount.discount_type,
            value=discount.value,
            amount=evaluation.discount_amount,
            percentage=evaluation.discount_percentage,
        ),
        discounted_price=evaluation.sale_price,
        unit_gross_profit=evaluation.unit_profit,
        profit_percentage_on_cost=evaluation.profit_percentage_on_cost,
        campaign_start=schedule.campaign_start,
        campaign_end=schedule.campaign_end,
        share_time=schedule.share_time,
        platform=schedule.platform,
        reasons=(reason,),
        warnings=tuple(dict.fromkeys(evaluation.blocking_reasons + (reason,))),
    )


def _not_recommended(
    settings: EffectiveCampaignSettings,
    blocked: CampaignDecision,
    warnings: tuple[str, ...],
) -> CampaignRecommendation:
    return CampaignRecommendation(
        mode="ready",
        status="not_recommended",
        applicable=False,
        effective_settings=settings,
        system_recommendation=blocked,
        final_decision=None,
        decision_score=0,
        estimated_additional_revenue=None,
        warnings=tuple(dict.fromkeys(warnings + blocked.warnings)),
        alternative_recommendations=(),
    )


def _image_average(image: ImageAnalysis) -> float:
    values = (
        image.photo_quality_score,
        image.light_score,
        image.sharpness_score,
        image.background_score,
        image.product_visibility_score,
    )
    if image.framing_score is not None:
        values += (image.framing_score,)
    return sum(values) / len(values)


def _text_level_score(value: str) -> float:
    normalized = value.casefold()
    if "yüksek" in normalized or "high" in normalized:
        return 100
    if "orta" in normalized or "medium" in normalized:
        return 60
    if "düşük" in normalized or "low" in normalized:
        return 20
    return 50
