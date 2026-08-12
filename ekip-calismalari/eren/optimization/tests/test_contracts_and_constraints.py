"""Regression tests for financial rules and the public JSON contracts."""

from __future__ import annotations

import copy
import json
import unittest
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from eren_optimization.constraints import evaluate_discount_candidate
from eren_optimization.decision_variables import (
    CampaignGoal,
    DiscountCandidate,
    DiscountSource,
    DiscountType,
    EffectiveCampaignSettings,
)
from eren_optimization.models import CampaignRecommendation, Product
from eren_optimization.validation import validate_campaign_payload
from jsonschema import Draft202012Validator, FormatChecker

EREN_ROOT = Path(__file__).parents[2]
SAMPLE_PATH = EREN_ROOT / "integration" / "sample-json" / "lego-set-demo.json"
INPUT_SCHEMA_PATH = (
    EREN_ROOT / "integration" / "api-contracts" / "campaign-input.schema.json"
)
OUTPUT_SCHEMA_PATH = (
    EREN_ROOT / "integration" / "api-contracts" / "campaign-output.schema.json"
)


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class DiscountConstraintRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = EffectiveCampaignSettings(
            profit_target_percentage=0,
            max_automatic_discount_percentage=30,
            goals=({"goal": "clear_stock", "priority": 1},),
        )

    def test_json_enum_strings_are_coerced_before_branching(self) -> None:
        candidate = DiscountCandidate(
            discount_type="percentage", value=20, source="user_override"
        )

        result = evaluate_discount_candidate(
            Product("Lego", "Oyuncak", 199, 90, 10),
            self.settings,
            candidate,
        )

        self.assertIs(candidate.discount_type, DiscountType.PERCENTAGE)
        self.assertIs(candidate.source, DiscountSource.USER_OVERRIDE)
        self.assertEqual(39.8, result.discount_amount)
        self.assertTrue(result.manual_override)

    def test_unknown_json_enum_is_rejected_explicitly(self) -> None:
        with self.assertRaisesRegex(ValueError, "discount_type must be one of"):
            DiscountCandidate("percent", 10)

    def test_percentage_rounding_preserves_money_identity(self) -> None:
        result = evaluate_discount_candidate(
            Product("Ürün", "Kategori", 99.99, 40, 1),
            self.settings,
            DiscountCandidate("percentage", 50),
        )

        self.assertEqual(50.0, result.sale_price)
        self.assertEqual(49.99, result.discount_amount)
        self.assertEqual(
            Decimal("99.99"),
            Decimal(str(result.sale_price)) + Decimal(str(result.discount_amount)),
        )

    def test_fixed_discount_with_more_than_two_decimals_is_blocked(self) -> None:
        result = evaluate_discount_candidate(
            Product("Ürün", "Kategori", 100, 40, 1),
            self.settings,
            DiscountCandidate("fixed_amount", 5.111),
        )

        self.assertFalse(result.can_apply)
        self.assertIn(
            "Sabit indirim en fazla iki ondalık basamak içerebilir.",
            result.blocking_reasons,
        )

    def test_huge_and_non_finite_values_are_blocked_without_decimal_crash(self) -> None:
        huge = evaluate_discount_candidate(
            Product("Ürün", "Kategori", 1e30, 10, 1),
            self.settings,
            DiscountCandidate("fixed_amount", 5),
        )
        non_finite = evaluate_discount_candidate(
            Product("Ürün", "Kategori", 100, 10, 1),
            self.settings,
            DiscountCandidate("fixed_amount", float("nan")),
        )

        self.assertFalse(huge.can_apply)
        self.assertTrue(any("en fazla" in reason for reason in huge.blocking_reasons))
        self.assertFalse(non_finite.can_apply)
        self.assertIn(
            "İndirim değeri sonlu bir sayı olmalıdır.",
            non_finite.blocking_reasons,
        )


class InputContractRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = _load_json(INPUT_SCHEMA_PATH)
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )
        cls.sample = _load_json(SAMPLE_PATH)

    def assertSchemaValid(self, payload: dict) -> None:
        errors = sorted(self.validator.iter_errors(payload), key=lambda error: list(error.path))
        self.assertEqual([], [error.message for error in errors])

    def assertSchemaInvalid(self, payload: dict) -> None:
        self.assertTrue(list(self.validator.iter_errors(payload)))

    def test_complete_sample_is_ready_and_schema_valid(self) -> None:
        self.assertSchemaValid(self.sample)
        report = validate_campaign_payload(self.sample)
        self.assertEqual("ready", report.mode)
        self.assertTrue(report.valid_for_campaign)

    def test_missing_or_null_campaign_candidates_means_preview(self) -> None:
        for value in ("missing", None):
            with self.subTest(value=value):
                payload = copy.deepcopy(self.sample)
                if value == "missing":
                    del payload["ml_prediction"]["campaign_candidates"]
                else:
                    payload["ml_prediction"]["campaign_candidates"] = None
                self.assertSchemaValid(payload)
                report = validate_campaign_payload(payload)
                self.assertEqual("preview", report.mode)
                self.assertFalse(report.valid_for_campaign)

    def test_campaign_candidate_count_is_bounded(self) -> None:
        payload = copy.deepcopy(self.sample)
        candidate = payload["ml_prediction"]["campaign_candidates"][0]
        payload["ml_prediction"]["campaign_candidates"] = [
            copy.deepcopy(candidate) for _ in range(21)
        ]

        self.assertSchemaInvalid(payload)
        self.assertEqual("invalid", validate_campaign_payload(payload).mode)

    def test_explicit_null_ai_blocks_are_valid_preview_inputs(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["image_analysis"] = None
        payload["ml_prediction"] = None

        self.assertSchemaValid(payload)
        report = validate_campaign_payload(payload)
        self.assertEqual("preview", report.mode)
        self.assertEqual(2, len(report.warnings))

    def test_whitespace_product_text_is_rejected_by_both_validators(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["product"]["name"] = "  \t"

        self.assertSchemaInvalid(payload)
        self.assertEqual("invalid", validate_campaign_payload(payload).mode)

    def test_money_precision_and_backend_max_are_aligned(self) -> None:
        boundary = copy.deepcopy(self.sample)
        boundary["product"]["price"] = 9999999999.99
        boundary["product"]["cost"] = 9999999999.99
        self.assertSchemaValid(boundary)
        self.assertEqual("ready", validate_campaign_payload(boundary).mode)

        for bad_value in (12.345, 10000000000, 1e30):
            with self.subTest(bad_value=bad_value):
                payload = copy.deepcopy(self.sample)
                payload["product"]["price"] = bad_value
                self.assertSchemaInvalid(payload)
                self.assertEqual("invalid", validate_campaign_payload(payload).mode)

        # Infinity is not a JSON number, but callers may still invoke the
        # Python validator with it before serialization.
        non_finite = copy.deepcopy(self.sample)
        non_finite["product"]["price"] = float("inf")
        self.assertEqual("invalid", validate_campaign_payload(non_finite).mode)

    def test_fixed_discount_cent_precision_is_enforced(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["campaign_request"]["manual_discount"] = {
            "discount_type": "fixed_amount",
            "value": 5.111,
        }

        self.assertSchemaInvalid(payload)
        self.assertEqual("invalid", validate_campaign_payload(payload).mode)

    def test_goal_order_and_goal_uniqueness_are_enforced(self) -> None:
        unordered = copy.deepcopy(self.sample)
        unordered["campaign_request"]["goals"][1]["priority"] = 3
        duplicate = copy.deepcopy(self.sample)
        duplicate["campaign_request"]["goals"][1]["goal"] = "clear_stock"

        for payload in (unordered, duplicate):
            with self.subTest(goals=payload["campaign_request"]["goals"]):
                self.assertSchemaInvalid(payload)
                self.assertEqual("invalid", validate_campaign_payload(payload).mode)

    def test_suggested_goal_and_confidence_null_pairing_is_enforced(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["ml_prediction"]["suggested_goal"] = None

        self.assertSchemaInvalid(payload)
        self.assertEqual("invalid", validate_campaign_payload(payload).mode)

    def test_invalid_candidate_time_order_is_rejected_by_python_rules(self) -> None:
        payload = copy.deepcopy(self.sample)
        candidate = payload["ml_prediction"]["campaign_candidates"][0]
        candidate["share_time"] = "2026-07-16T10:00:00+03:00"

        self.assertEqual("invalid", validate_campaign_payload(payload).mode)


class OutputContractRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = _load_json(OUTPUT_SCHEMA_PATH)
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )

    @staticmethod
    def _decision(*, source: str = "system", can_apply: bool = True) -> dict:
        return {
            "source": source,
            "can_apply": can_apply,
            "discount": {
                "discount_type": "percentage",
                "value": 10,
                "amount": 10,
                "percentage": 10,
            },
            "discounted_price": 90,
            "unit_gross_profit": 40,
            "profit_percentage_on_cost": 80,
            "campaign_start": "2026-07-15T12:00:00+03:00",
            "campaign_end": "2026-07-17T18:00:00+03:00",
            "share_time": "2026-07-15T10:00:00+03:00",
            "platform": "instagram",
            "reasons": ["Stok riski yüksek."],
            "warnings": [],
        }

    @staticmethod
    def _base() -> dict:
        return {
            "demo_mode": True,
            "analysis_mode": "fast",
            "analysis_run_id": str(uuid4()),
            "analysis_sources": {
                "image_analysis": "demo",
                "ml_prediction": "demo",
            },
            "effective_settings": {
                "profit_target_percentage": 0,
                "max_automatic_discount_percentage": 30,
                "goals": [{"goal": "clear_stock", "priority": 1}],
            },
            "alternative_recommendations": [],
            "warnings": [],
        }

    def test_valid_recommended_and_preview_states(self) -> None:
        recommended = {
            **self._base(),
            "mode": "ready",
            "status": "recommended",
            "applicable": True,
            "system_recommendation": self._decision(),
            "alternative_recommendations": [
                {
                    "rank": 2,
                    "decision": self._decision(),
                    "decision_score": 78,
                    "estimated_additional_revenue": 300,
                }
            ],
            "final_decision": self._decision(),
            "decision_score": 82,
            "estimated_additional_revenue": 450,
        }
        preview = {
            **self._base(),
            "mode": "preview",
            "status": "preview",
            "applicable": False,
            "system_recommendation": None,
            "alternative_recommendations": [],
            "final_decision": None,
            "decision_score": None,
            "estimated_additional_revenue": None,
        }

        self.assertEqual([], list(self.validator.iter_errors(recommended)))
        self.assertEqual([], list(self.validator.iter_errors(preview)))

    def test_recommended_state_cannot_be_false_or_missing_decisions(self) -> None:
        payload = {
            **self._base(),
            "mode": "ready",
            "status": "recommended",
            "applicable": False,
            "system_recommendation": None,
            "alternative_recommendations": [],
            "final_decision": None,
            "decision_score": 82,
            "estimated_additional_revenue": 450,
        }

        self.assertTrue(list(self.validator.iter_errors(payload)))

    def test_preview_cannot_carry_a_decision(self) -> None:
        payload = {
            **self._base(),
            "mode": "preview",
            "status": "preview",
            "applicable": False,
            "system_recommendation": self._decision(),
            "alternative_recommendations": [],
            "final_decision": None,
            "decision_score": None,
            "estimated_additional_revenue": None,
        }

        self.assertTrue(list(self.validator.iter_errors(payload)))

    def test_domain_model_rejects_inconsistent_recommended_state(self) -> None:
        settings = EffectiveCampaignSettings(
            0, 30, ({"goal": CampaignGoal.CLEAR_STOCK, "priority": 1},)
        )
        with self.assertRaisesRegex(ValueError, "must be applicable"):
            CampaignRecommendation(
                mode="ready",
                status="recommended",
                applicable=False,
                effective_settings=settings,
                system_recommendation=None,
                final_decision=None,
                decision_score=80,
                estimated_additional_revenue=10,
                warnings=(),
            )


if __name__ == "__main__":
    unittest.main()
