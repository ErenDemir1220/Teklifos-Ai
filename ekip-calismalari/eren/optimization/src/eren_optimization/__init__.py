"""Week 2 public API for Eren's EsnafOS AI optimization module."""

from .constraints import ConstraintEvaluation, evaluate_discount_candidate
from .decision_variables import (
    BusinessSettings,
    CampaignGoal,
    CampaignGoalPriority,
    DiscountCandidate,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
    ProductCampaignSettings,
    resolve_campaign_settings,
)
from .engine import CampaignInputError, generate_campaign_recommendation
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
from .validation import ValidationIssue, ValidationReport, validate_campaign_payload

__all__ = [
    "BusinessSettings",
    "CampaignAlternative",
    "CampaignCandidatePrediction",
    "CampaignDecision",
    "CampaignGoal",
    "CampaignGoalPriority",
    "CampaignInputError",
    "CampaignRecommendation",
    "ConstraintEvaluation",
    "DiscountBreakdown",
    "DiscountCandidate",
    "DiscountSource",
    "DiscountType",
    "EffectiveCampaignSettings",
    "ImageAnalysis",
    "MLPrediction",
    "Product",
    "ProductCampaignSettings",
    "ValidationIssue",
    "ValidationReport",
    "evaluate_discount_candidate",
    "generate_campaign_recommendation",
    "resolve_campaign_settings",
    "validate_campaign_payload",
]
