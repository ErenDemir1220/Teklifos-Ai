"""Rule-based recommendation engine and Lego integration tests."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from uuid import uuid4

from eren_optimization import (
    CampaignInputError,
    DiscountSource,
    generate_campaign_recommendation,
)
from jsonschema import Draft202012Validator, FormatChecker

EREN_ROOT = Path(__file__).parents[2]
SAMPLE_PATH = EREN_ROOT / "integration" / "sample-json" / "lego-set-demo.json"
OUTPUT_SCHEMA_PATH = (
    EREN_ROOT / "integration" / "api-contracts" / "campaign-output.schema.json"
)


class CampaignEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        schema = json.loads(OUTPUT_SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        cls.output_validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )

    @staticmethod
    def _backend_output(engine_output: dict) -> dict:
        """Add fields owned by the API boundary to a pure engine result."""

        return {
            **engine_output,
            "demo_mode": True,
            "analysis_mode": "fast",
            "analysis_run_id": str(uuid4()),
            "analysis_sources": {
                "image_analysis": "demo",
                "ml_prediction": "demo",
            },
        }

    def test_lego_produces_main_and_two_distinct_alternatives(self) -> None:
        result = generate_campaign_recommendation(self.sample)

        self.assertEqual("recommended", result.status)
        self.assertTrue(result.applicable)
        self.assertEqual(30, result.system_recommendation.discount.value)
        self.assertEqual(2, len(result.alternative_recommendations))
        self.assertEqual((2, 3), tuple(a.rank for a in result.alternative_recommendations))
        sale_prices = {
            result.system_recommendation.discounted_price,
            *(a.decision.discounted_price for a in result.alternative_recommendations),
        }
        self.assertEqual(3, len(sale_prices))
        self.assertEqual(
            {"percentage", "fixed_amount"},
            {
                result.system_recommendation.discount.discount_type.value,
                *(a.decision.discount.discount_type.value for a in result.alternative_recommendations),
            },
        )

    def test_engine_output_can_be_augmented_to_public_json_schema(self) -> None:
        result = generate_campaign_recommendation(self.sample)
        output = self._backend_output(result.to_dict())

        errors = sorted(
            self.output_validator.iter_errors(output),
            key=lambda error: list(error.path),
        )
        self.assertEqual([], [error.message for error in errors])
        self.assertGreater(result.estimated_additional_revenue, 0)

    def test_backend_augmented_output_matches_public_json_schema(self) -> None:
        result = self._backend_output(
            generate_campaign_recommendation(self.sample).to_dict()
        )
        result.update(
            {
                "campaign_id": str(uuid4()),
                "selected_decision_rank": 1,
                "selected_recommendation": {
                    "selection": "main",
                    "alternative_rank": None,
                },
                "main_recommendation_metrics": {
                    "decision_score": result["decision_score"],
                    "estimated_additional_revenue": result[
                        "estimated_additional_revenue"
                    ],
                },
            }
        )

        errors = sorted(
            self.output_validator.iter_errors(result),
            key=lambda error: list(error.path),
        )
        self.assertEqual([], [error.message for error in errors])

    def test_missing_ai_returns_non_applicable_preview(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["ml_prediction"] = None

        result = generate_campaign_recommendation(payload)

        self.assertEqual("preview", result.mode)
        self.assertFalse(result.applicable)
        self.assertIsNone(result.system_recommendation)
        self.assertEqual((), result.alternative_recommendations)

    def test_owner_override_becomes_final_without_erasing_system_choice(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["product"]["cost"] = 150
        payload["campaign_request"]["product_profit_target_percentage"] = 20
        payload["campaign_request"]["manual_discount"] = {
            "discount_type": "percentage",
            "value": 20,
        }

        result = generate_campaign_recommendation(payload)

        self.assertIs(result.system_recommendation.source, DiscountSource.SYSTEM)
        self.assertIs(result.final_decision.source, DiscountSource.USER_OVERRIDE)
        self.assertEqual(20, result.final_decision.discount.value)
        self.assertTrue(result.final_decision.can_apply)
        self.assertTrue(any("manuel" in warning.casefold() for warning in result.warnings))
        self.assertTrue(
            any("kâr hedefinin altına" in warning for warning in result.warnings)
        )
        self.assertFalse(
            any("koruyor" in reason for reason in result.final_decision.reasons)
        )
        self.assertTrue(
            any("geçersiz" in reason for reason in result.final_decision.reasons)
        )

    def test_large_valid_revenue_estimate_matches_output_contract(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["product"].update(
            {
                "price": 9_999_999_999.99,
                "cost": 0,
                "stock": 1_000_000,
            }
        )
        payload["ml_prediction"]["baseline_expected_sales"] = 0
        payload["ml_prediction"]["campaign_expected_sales"] = 1_000_000
        payload["ml_prediction"]["campaign_candidates"][0][
            "expected_sales"
        ] = 1_000_000

        result = generate_campaign_recommendation(payload)
        output = self._backend_output(result.to_dict())
        errors = sorted(
            self.output_validator.iter_errors(output),
            key=lambda error: list(error.path),
        )

        self.assertEqual([], [error.message for error in errors])
        self.assertGreater(result.estimated_additional_revenue, 9_999_999_999.99)
        self.assertLessEqual(
            result.estimated_additional_revenue,
            9_999_999_999_990_000,
        )

    def test_zero_stock_is_not_recommended(self) -> None:
        payload = copy.deepcopy(self.sample)
        payload["product"]["stock"] = 0

        result = generate_campaign_recommendation(payload)

        self.assertEqual("not_recommended", result.status)
        self.assertFalse(result.applicable)
        self.assertFalse(result.system_recommendation.can_apply)
        self.assertEqual((), result.alternative_recommendations)

    def test_invalid_product_raises_structured_input_error(self) -> None:
        payload = copy.deepcopy(self.sample)
        del payload["product"]["price"]

        with self.assertRaises(CampaignInputError) as caught:
            generate_campaign_recommendation(payload)

        self.assertTrue(any(issue.field == "product.price" for issue in caught.exception.issues))


if __name__ == "__main__":
    unittest.main()
