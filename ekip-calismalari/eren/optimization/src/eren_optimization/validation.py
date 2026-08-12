"""Week 2 validation rules for campaign input data."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .decision_variables import CampaignGoal, DiscountType

_RFC3339_DATETIME = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)
_MONEY_QUANTUM = Decimal("0.01")
_MONEY_MAX = Decimal("9999999999.99")
_MAX_QUANTITY = 1_000_000_000
_MAX_EXPECTED_SALES = Decimal(1000000)
_MAX_CAMPAIGN_CANDIDATES = 20


@dataclass(frozen=True)
class ValidationIssue:
    field: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    mode: str
    valid_for_campaign: bool
    errors: tuple[ValidationIssue, ...]
    warnings: tuple[ValidationIssue, ...]


def _to_decimal(value: Any) -> Decimal | None:
    if not isinstance(value, (int, float, Decimal)) or isinstance(value, bool):
        return None
    try:
        converted = Decimal(str(value))
    except (InvalidOperation, OverflowError, ValueError):
        return None
    return converted if converted.is_finite() else None


def _is_money(value: Any) -> bool:
    converted = _to_decimal(value)
    if converted is None or not Decimal(0) <= converted <= _MONEY_MAX:
        return False
    try:
        return converted == converted.quantize(_MONEY_QUANTUM)
    except InvalidOperation:
        return False


def _validate_score_block(
    data: Mapping[str, Any],
    fields: Sequence[str],
    prefix: str,
    errors: list[ValidationIssue],
) -> None:
    for field in fields:
        value = data.get(field)
        path = f"{prefix}.{field}"
        converted = _to_decimal(value)
        if converted is None:
            errors.append(ValidationIssue(path, "0-100 arasında sayısal değer gerekli."))
        elif not Decimal(0) <= converted <= Decimal(100):
            errors.append(ValidationIssue(path, "Değer 0-100 arasında olmalıdır."))


def _validate_allowed_fields(
    data: Mapping[str, Any],
    allowed: set[str],
    prefix: str,
    errors: list[ValidationIssue],
) -> None:
    for field in data.keys() - allowed:
        path = f"{prefix}.{field}" if prefix else str(field)
        errors.append(ValidationIssue(path, "Tanımsız alan gönderilemez."))


def _parse_rfc3339_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not _RFC3339_DATETIME.fullmatch(value):
        return None
    normalized = value[:-1] + "+00:00" if value[-1] in "Zz" else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def validate_campaign_payload(payload: Mapping[str, Any]) -> ValidationReport:
    """Validate input without producing a campaign recommendation.

    Missing AI module outputs place the request in preview mode. Critical
    product or settings errors always prevent both preview and real use.
    """

    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    if not isinstance(payload, Mapping):
        return ValidationReport(
            mode="invalid",
            valid_for_campaign=False,
            errors=(ValidationIssue("payload", "Girdi bir JSON nesnesi olmalıdır."),),
            warnings=(),
        )

    _validate_allowed_fields(
        payload,
        {
            "product",
            "business_settings",
            "campaign_request",
            "image_analysis",
            "ml_prediction",
        },
        "",
        errors,
    )

    product = payload.get("product")
    if not isinstance(product, Mapping):
        errors.append(ValidationIssue("product", "Ürün bilgileri zorunludur."))
    else:
        _validate_allowed_fields(
            product, {"name", "category", "price", "cost", "stock"}, "product", errors
        )
        text_limits = {"name": 160, "category": 120}
        for field, max_length in text_limits.items():
            value = product.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(
                    ValidationIssue(f"product.{field}", "Boş bırakılamaz.")
                )
            elif len(value) > max_length:
                errors.append(
                    ValidationIssue(
                        f"product.{field}",
                        f"En fazla {max_length} karakter olabilir.",
                    )
                )
        for field in ("price", "cost"):
            value = product.get(field)
            converted = _to_decimal(value)
            if converted is None:
                errors.append(
                    ValidationIssue(f"product.{field}", "Sayısal değer gerekli.")
                )
            elif converted < 0 or (field == "price" and converted == 0):
                errors.append(
                    ValidationIssue(
                        f"product.{field}",
                        "Fiyat sıfırdan büyük, maliyet ise negatif olmayan bir değer olmalıdır.",
                    )
                )
            elif not _is_money(value):
                errors.append(
                    ValidationIssue(
                        f"product.{field}",
                        "Parasal değer en fazla 9.999.999.999,99 olmalı ve "
                        "iki ondalık basamak içermelidir.",
                    )
                )
        stock = product.get("stock")
        if (
            isinstance(stock, bool)
            or not isinstance(stock, int)
            or not 0 <= stock <= _MAX_QUANTITY
        ):
            errors.append(
                ValidationIssue(
                    "product.stock",
                    "Stok 0 ile 1.000.000.000 arasında tam sayı olmalıdır.",
                )
            )

    business = payload.get("business_settings")
    if not isinstance(business, Mapping):
        errors.append(
            ValidationIssue("business_settings", "Genel işletme ayarları zorunludur.")
        )
    else:
        _validate_allowed_fields(
            business,
            {
                "default_profit_target_percentage",
                "max_automatic_discount_percentage",
            },
            "business_settings",
            errors,
        )
        profit_target = business.get("default_profit_target_percentage")
        converted_profit_target = _to_decimal(profit_target)
        if converted_profit_target is None or not (
            Decimal(-50) <= converted_profit_target <= Decimal(100)
        ):
            errors.append(
                ValidationIssue(
                    "business_settings.default_profit_target_percentage",
                    "Genel kâr hedefi -50 ile 100 arasında olmalıdır.",
                )
            )
        max_discount = business.get("max_automatic_discount_percentage")
        converted_max_discount = _to_decimal(max_discount)
        if converted_max_discount is None or not (
            Decimal(0) <= converted_max_discount <= Decimal(100)
        ):
            errors.append(
                ValidationIssue(
                    "business_settings.max_automatic_discount_percentage",
                    "Otomatik indirim sınırı 0-100 arasında olmalıdır.",
                )
            )

    request = payload.get("campaign_request")
    if not isinstance(request, Mapping):
        errors.append(
            ValidationIssue("campaign_request", "Kampanya tercihleri zorunludur.")
        )
    else:
        _validate_allowed_fields(
            request,
            {
                "product_profit_target_percentage",
                "product_max_automatic_discount_percentage",
                "goals",
                "manual_discount",
            },
            "campaign_request",
            errors,
        )
        for field in (
            "product_profit_target_percentage",
            "product_max_automatic_discount_percentage",
        ):
            if field not in request:
                errors.append(
                    ValidationIssue(
                        f"campaign_request.{field}",
                        "Ürün özel ayarı seçilmeyecekse bu alan null gönderilmelidir.",
                    )
                )

        product_profit = request.get("product_profit_target_percentage")
        converted_product_profit = _to_decimal(product_profit)
        if product_profit is not None and (
            converted_product_profit is None
            or not Decimal(-50) <= converted_product_profit <= Decimal(100)
        ):
            errors.append(
                ValidationIssue(
                    "campaign_request.product_profit_target_percentage",
                    "Ürün kâr hedefi boş olmalı veya -50 ile 100 arasında olmalıdır.",
                )
            )

        product_limit = request.get("product_max_automatic_discount_percentage")
        converted_product_limit = _to_decimal(product_limit)
        if product_limit is not None and (
            converted_product_limit is None
            or not Decimal(0) <= converted_product_limit <= Decimal(100)
        ):
            errors.append(
                ValidationIssue(
                    "campaign_request.product_max_automatic_discount_percentage",
                    "Ürün indirim sınırı boş olmalı veya 0-100 arasında olmalıdır.",
                )
            )

        goals = request.get("goals")
        if not isinstance(goals, list) or not goals:
            errors.append(
                ValidationIssue(
                    "campaign_request.goals", "En az bir kampanya amacı seçilmelidir."
                )
            )
        else:
            if len(goals) > 4:
                errors.append(
                    ValidationIssue(
                        "campaign_request.goals",
                        "En fazla dört kampanya amacı seçilebilir.",
                    )
                )
            goal_names: list[str] = []
            priorities: list[int] = []
            allowed_goals = {goal.value for goal in CampaignGoal}
            for index, goal_item in enumerate(goals):
                path = f"campaign_request.goals[{index}]"
                if not isinstance(goal_item, Mapping):
                    errors.append(ValidationIssue(path, "Amaç bir nesne olmalıdır."))
                    continue
                _validate_allowed_fields(
                    goal_item, {"goal", "priority"}, path, errors
                )
                goal_name = goal_item.get("goal")
                priority = goal_item.get("priority")
                if not isinstance(goal_name, str) or goal_name not in allowed_goals:
                    errors.append(ValidationIssue(f"{path}.goal", "Geçersiz amaç."))
                else:
                    goal_names.append(str(goal_name))
                if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
                    errors.append(
                        ValidationIssue(
                            f"{path}.priority", "Öncelik 1 veya daha büyük tam sayı olmalıdır."
                        )
                    )
                else:
                    priorities.append(priority)
            if len(goal_names) != len(set(goal_names)):
                errors.append(
                    ValidationIssue(
                        "campaign_request.goals", "Aynı amaç birden fazla seçilemez."
                    )
                )
            if len(priorities) != len(set(priorities)):
                errors.append(
                    ValidationIssue(
                        "campaign_request.goals", "Amaç öncelikleri benzersiz olmalıdır."
                    )
                )
            if len(priorities) == len(goals) and priorities != list(
                range(1, len(goals) + 1)
            ):
                errors.append(
                    ValidationIssue(
                        "campaign_request.goals",
                        "Amaç öncelikleri listedeki sırayla 1'den başlamalıdır.",
                    )
                )

        manual_discount = request.get("manual_discount")
        if manual_discount is not None:
            if not isinstance(manual_discount, Mapping):
                errors.append(
                    ValidationIssue(
                        "campaign_request.manual_discount", "Nesne olmalıdır."
                    )
                )
            else:
                _validate_allowed_fields(
                    manual_discount,
                    {"discount_type", "value"},
                    "campaign_request.manual_discount",
                    errors,
                )
                discount_type = manual_discount.get("discount_type")
                value = manual_discount.get("value")
                converted_value = _to_decimal(value)
                allowed_types = {item.value for item in DiscountType}
                if (
                    not isinstance(discount_type, str)
                    or discount_type not in allowed_types
                ):
                    errors.append(
                        ValidationIssue(
                            "campaign_request.manual_discount.discount_type",
                            "İndirim türü percentage veya fixed_amount olmalıdır.",
                        )
                    )
                if converted_value is None or converted_value < 0:
                    errors.append(
                        ValidationIssue(
                            "campaign_request.manual_discount.value",
                            "İndirim negatif olmayan sayısal bir değer olmalıdır.",
                        )
                    )
                elif discount_type == DiscountType.PERCENTAGE.value and (
                    converted_value != converted_value.to_integral_value()
                    or converted_value > 100
                ):
                    errors.append(
                        ValidationIssue(
                            "campaign_request.manual_discount.value",
                            "Yüzdelik indirim 0-100 arasında tam sayı olmalıdır.",
                        )
                    )
                elif discount_type == DiscountType.FIXED_AMOUNT.value:
                    if not _is_money(value):
                        errors.append(
                            ValidationIssue(
                                "campaign_request.manual_discount.value",
                                "Sabit indirim en fazla 9.999.999.999,99 olmalı "
                                "ve iki ondalık basamak içermelidir.",
                            )
                        )
                    else:
                        product_price = (
                            _to_decimal(product.get("price"))
                            if isinstance(product, Mapping)
                            else None
                        )
                        if (
                            product_price is not None
                            and converted_value > product_price
                        ):
                            errors.append(
                                ValidationIssue(
                                    "campaign_request.manual_discount.value",
                                    "Sabit indirim ürün fiyatını aşamaz.",
                                )
                            )

    image = payload.get("image_analysis")
    ml_prediction = payload.get("ml_prediction")
    preview_mode = False

    if image is None:
        preview_mode = True
        warnings.append(
            ValidationIssue(
                "image_analysis",
                "Görüntü analizi eksik; sonuç yalnızca ön izleme olabilir.",
            )
        )
    elif not isinstance(image, Mapping):
        errors.append(ValidationIssue("image_analysis", "Nesne olmalıdır."))
    else:
        _validate_allowed_fields(
            image,
            {
                "photo_quality_score",
                "light_score",
                "sharpness_score",
                "background_score",
                "product_visibility_score",
                "framing_score",
            },
            "image_analysis",
            errors,
        )
        _validate_score_block(
            image,
            (
                "photo_quality_score",
                "light_score",
                "sharpness_score",
                "background_score",
                "product_visibility_score",
            ),
            "image_analysis",
            errors,
        )
        if "framing_score" in image and image["framing_score"] is not None:
            _validate_score_block(image, ("framing_score",), "image_analysis", errors)

    if ml_prediction is None:
        preview_mode = True
        warnings.append(
            ValidationIssue(
                "ml_prediction",
                "Makine öğrenmesi çıktısı eksik; sonuç yalnızca ön izleme olabilir.",
            )
        )
    elif not isinstance(ml_prediction, Mapping):
        errors.append(ValidationIssue("ml_prediction", "Nesne olmalıdır."))
    else:
        _validate_allowed_fields(
            ml_prediction,
            {
                "sales_potential",
                "stock_risk",
                "campaign_success_probability",
                "baseline_expected_sales",
                "campaign_expected_sales",
                "suggested_goal",
                "suggested_goal_confidence",
                "campaign_candidates",
            },
            "ml_prediction",
            errors,
        )
        for field in ("sales_potential", "stock_risk"):
            value = ml_prediction.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(
                    ValidationIssue(f"ml_prediction.{field}", "Boş bırakılamaz.")
                )
            elif len(value) > 64:
                errors.append(
                    ValidationIssue(
                        f"ml_prediction.{field}", "En fazla 64 karakter olabilir."
                    )
                )
        probability = ml_prediction.get("campaign_success_probability")
        converted_probability = _to_decimal(probability)
        if converted_probability is None or not (
            Decimal(0) <= converted_probability <= Decimal(1)
        ):
            errors.append(
                ValidationIssue(
                    "ml_prediction.campaign_success_probability",
                    "Olasılık 0-1 arasında olmalıdır.",
                )
            )
        for field in ("baseline_expected_sales", "campaign_expected_sales"):
            if field in ml_prediction and ml_prediction[field] is not None:
                value = ml_prediction[field]
                converted_value = _to_decimal(value)
                if converted_value is None or not (
                    Decimal(0) <= converted_value <= _MAX_EXPECTED_SALES
                ):
                    errors.append(
                        ValidationIssue(
                            f"ml_prediction.{field}",
                            "0 ile 1.000.000 arasında sayısal değer gerekli.",
                        )
                    )

        suggested_goal_present = "suggested_goal" in ml_prediction
        suggested_confidence_present = "suggested_goal_confidence" in ml_prediction
        if suggested_goal_present != suggested_confidence_present:
            errors.append(
                ValidationIssue(
                    "ml_prediction.suggested_goal",
                    "ML amaç önerisi ve güven skoru birlikte gönderilmelidir.",
                )
            )
        elif suggested_goal_present:
            suggested_goal = ml_prediction.get("suggested_goal")
            confidence = ml_prediction.get("suggested_goal_confidence")
            if (suggested_goal is None) != (confidence is None):
                errors.append(
                    ValidationIssue(
                        "ml_prediction.suggested_goal",
                        "ML amaç önerisi ve güven skoru birlikte boş veya dolu olmalıdır.",
                    )
                )
            elif suggested_goal is not None:
                allowed_goals = {goal.value for goal in CampaignGoal}
                if (
                    not isinstance(suggested_goal, str)
                    or suggested_goal not in allowed_goals
                ):
                    errors.append(
                        ValidationIssue(
                            "ml_prediction.suggested_goal", "Geçersiz ML amaç önerisi."
                        )
                    )
                converted_confidence = _to_decimal(confidence)
                if converted_confidence is None or not (
                    Decimal(0) <= converted_confidence <= Decimal(1)
                ):
                    errors.append(
                        ValidationIssue(
                            "ml_prediction.suggested_goal_confidence",
                            "ML amaç güven skoru 0-1 arasında olmalıdır.",
                        )
                    )

        if ml_prediction.get("campaign_candidates") is None:
            preview_mode = True
            warnings.append(
                ValidationIssue(
                    "ml_prediction.campaign_candidates",
                    "Tarih, saat ve kanal adayları eksik; sonuç yalnızca ön izleme olabilir.",
                )
            )
        else:
            candidates = ml_prediction["campaign_candidates"]
            if not isinstance(candidates, list) or not candidates:
                errors.append(
                    ValidationIssue(
                        "ml_prediction.campaign_candidates",
                        "En az bir tarih, saat ve kanal adayı gereklidir.",
                    )
                )
            else:
                if len(candidates) > _MAX_CAMPAIGN_CANDIDATES:
                    errors.append(
                        ValidationIssue(
                            "ml_prediction.campaign_candidates",
                            "En fazla 20 tarih, saat ve kanal adayı gönderilebilir.",
                        )
                    )
                for index, candidate in enumerate(candidates):
                    path = f"ml_prediction.campaign_candidates[{index}]"
                    if not isinstance(candidate, Mapping):
                        errors.append(ValidationIssue(path, "Aday bir nesne olmalıdır."))
                        continue
                    _validate_allowed_fields(
                        candidate,
                        {
                            "campaign_start",
                            "campaign_end",
                            "share_time",
                            "platform",
                            "predicted_success_probability",
                            "expected_sales",
                        },
                        path,
                        errors,
                    )
                    parsed_times: dict[str, datetime] = {}
                    for field in ("campaign_start", "campaign_end", "share_time"):
                        parsed_time = _parse_rfc3339_datetime(candidate.get(field))
                        if parsed_time is None:
                            errors.append(
                                ValidationIssue(
                                    f"{path}.{field}",
                                    "Saat dilimi içeren RFC 3339 tarih-saat değeri gerekli.",
                                )
                            )
                        else:
                            parsed_times[field] = parsed_time
                    if len(parsed_times) == 3 and not (
                        parsed_times["share_time"]
                        <= parsed_times["campaign_start"]
                        < parsed_times["campaign_end"]
                    ):
                        errors.append(
                            ValidationIssue(
                                path,
                                "Zaman sırası paylaşım <= kampanya başlangıcı < kampanya bitişi olmalıdır.",
                            )
                        )
                    platform = candidate.get("platform")
                    if not isinstance(platform, str) or not platform.strip():
                        errors.append(
                            ValidationIssue(f"{path}.platform", "Boş bırakılamaz.")
                        )
                    elif len(platform) > 64:
                        errors.append(
                            ValidationIssue(
                                f"{path}.platform", "En fazla 64 karakter olabilir."
                            )
                        )
                    candidate_probability = candidate.get(
                        "predicted_success_probability"
                    )
                    converted_candidate_probability = _to_decimal(
                        candidate_probability
                    )
                    if converted_candidate_probability is None or not (
                        Decimal(0)
                        <= converted_candidate_probability
                        <= Decimal(1)
                    ):
                        errors.append(
                            ValidationIssue(
                                f"{path}.predicted_success_probability",
                                "Olasılık 0-1 arasında olmalıdır.",
                            )
                        )
                    if (
                        "expected_sales" in candidate
                        and candidate["expected_sales"] is not None
                    ):
                        expected_sales = candidate["expected_sales"]
                        converted_expected_sales = _to_decimal(expected_sales)
                        if (
                            converted_expected_sales is None
                            or not (
                                Decimal(0)
                                <= converted_expected_sales
                                <= _MAX_EXPECTED_SALES
                            )
                        ):
                            errors.append(
                                ValidationIssue(
                                    f"{path}.expected_sales",
                                    "0 ile 1.000.000 arasında sayısal değer gerekli.",
                                )
                            )

    if errors:
        mode = "invalid"
    elif preview_mode:
        mode = "preview"
    else:
        mode = "ready"

    return ValidationReport(
        mode=mode,
        valid_for_campaign=mode == "ready",
        errors=tuple(errors),
        warnings=tuple(warnings),
    )
