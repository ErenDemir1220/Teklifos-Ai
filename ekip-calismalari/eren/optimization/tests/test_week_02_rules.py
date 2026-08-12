"""Somut Hafta 2 senaryoları için doğrulama testleri."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from eren_optimization.constraints import evaluate_discount_candidate
from eren_optimization.decision_variables import (
    CampaignGoal,
    CampaignGoalPriority,
    DiscountCandidate,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
)
from eren_optimization.models import Product
from eren_optimization.validation import validate_campaign_payload

SAMPLE_JSON = (
    Path(__file__).parents[2]
    / "integration"
    / "sample-json"
    / "lego-set-demo.json"
)


class WeekTwoRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.valid_payload = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))

    def test_complete_product_is_ready_for_campaign(self) -> None:
        report = validate_campaign_payload(self.valid_payload)

        self.assertEqual("ready", report.mode)
        self.assertTrue(report.valid_for_campaign)
        self.assertEqual((), report.errors)

    def test_missing_product_price_stops_campaign(self) -> None:
        payload = copy.deepcopy(self.valid_payload)
        del payload["product"]["price"]

        report = validate_campaign_payload(payload)

        self.assertEqual("invalid", report.mode)
        self.assertFalse(report.valid_for_campaign)
        self.assertTrue(
            any(issue.field == "product.price" for issue in report.errors)
        )

    def test_owner_can_override_profit_policy_with_warning(self) -> None:
        product = Product(
            name="Lego Seti",
            category="Oyuncak / Yapı Seti",
            price=199,
            cost=150,
            stock=48,
        )
        settings = EffectiveCampaignSettings(
            profit_target_percentage=20,
            max_automatic_discount_percentage=30,
            goals=(CampaignGoalPriority(CampaignGoal.CLEAR_STOCK, 1),),
        )
        system_result = evaluate_discount_candidate(
            product,
            settings,
            DiscountCandidate(DiscountType.PERCENTAGE, 20, DiscountSource.SYSTEM),
        )
        owner_result = evaluate_discount_candidate(
            product,
            settings,
            DiscountCandidate(
                DiscountType.PERCENTAGE,
                20,
                DiscountSource.USER_OVERRIDE,
            ),
        )

        self.assertFalse(system_result.can_apply)
        self.assertIn(
            "İndirim seçilen kâr hedefinin altına düşüyor.",
            system_result.blocking_reasons,
        )
        self.assertTrue(owner_result.can_apply)
        self.assertTrue(owner_result.manual_override)
        self.assertIn(
            "İndirim seçilen kâr hedefinin altına düşüyor.",
            owner_result.warnings,
        )


if __name__ == "__main__":
    unittest.main()
