"""Provider request payload builders for the shared analysis contract."""

from __future__ import annotations

from typing import Any

from .analysis_contracts import ANALYSIS_CONTRACT_VERSION
from .models import Business, Product
from .schemas import (
    AnalysisMode,
    CampaignImageAnalysisInput,
    CampaignRecommendationCreate,
)


def campaign_request_payload(
    payload: CampaignRecommendationCreate,
) -> dict[str, Any]:
    return {
        "profit_target_percentage": (
            float(payload.profit_target_percentage)
            if payload.profit_target_percentage is not None
            else None
        ),
        "max_automatic_discount_percentage": (
            float(payload.max_automatic_discount_percentage)
            if payload.max_automatic_discount_percentage is not None
            else None
        ),
        "goals": [item.model_dump(mode="json") for item in payload.goals],
        "manual_discount": (
            payload.manual_discount.model_dump(mode="json")
            if payload.manual_discount is not None
            else None
        ),
    }


def cv_request_payload(
    product: Product,
    *,
    request_id: str,
    analysis_mode: AnalysisMode,
    image_url: str | None = None,
) -> dict[str, Any]:
    return cv_subject_request_payload(
        subject_id=str(product.id),
        name=product.name,
        category=product.category,
        request_id=request_id,
        analysis_mode=analysis_mode,
        image_url=image_url,
    )


def cv_subject_request_payload(
    *,
    subject_id: str,
    name: str,
    category: str,
    request_id: str,
    analysis_mode: AnalysisMode,
    image_url: str | None,
) -> dict[str, Any]:
    requested_features = [
        "photo_quality_score",
        "light_score",
        "sharpness_score",
        "background_score",
        "product_visibility_score",
    ]
    if analysis_mode is AnalysisMode.DETAILED:
        requested_features.append("framing_score")
    return {
        "contract_version": ANALYSIS_CONTRACT_VERSION,
        "request_id": request_id,
        "analysis_mode": analysis_mode.value,
        "requested_features": requested_features,
        "product": {
            "id": subject_id,
            "name": name,
            "category": category,
            "image_url": image_url,
        },
    }


def ml_request_payload(
    payload: CampaignRecommendationCreate,
    product: Product,
    business: Business,
    image_analysis: CampaignImageAnalysisInput,
    *,
    request_id: str,
) -> dict[str, Any]:
    return {
        "contract_version": ANALYSIS_CONTRACT_VERSION,
        "request_id": request_id,
        "analysis_mode": payload.analysis_mode.value,
        "product": {
            "id": str(product.id),
            "name": product.name,
            "category": product.category,
            "price": float(product.price),
            "cost": float(product.cost),
            "stock": product.stock,
        },
        "business_settings": {
            "default_profit_target_percentage": float(
                business.default_profit_target_percentage
            ),
            "max_automatic_discount_percentage": float(
                business.max_automatic_discount_percentage
            ),
        },
        "campaign_request": campaign_request_payload(payload),
        "image_analysis": image_analysis.model_dump(mode="json"),
    }
