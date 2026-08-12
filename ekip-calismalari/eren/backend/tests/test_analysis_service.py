"""ML/CV provider adapter tests without external network access."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from urllib.request import Request
from uuid import uuid4


class AnalysisServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        # Import after test discovery has loaded the API test module, which owns
        # the process-wide backend environment and temporary database setup.
        from esnafos_backend import analysis_service
        from esnafos_backend.models import Business, Product
        from esnafos_backend.schemas import AnalysisMode, CampaignRecommendationCreate

        self.analysis_service = analysis_service
        self.analysis_mode = AnalysisMode
        admin_id = uuid4()
        business_id = uuid4()
        self.business = Business(
            id=business_id,
            name="Lego Dükkânı",
            sector="Perakende",
            city="Ankara",
            admin_user_id=admin_id,
            default_profit_target_percentage=Decimal(0),
            max_automatic_discount_percentage=Decimal(30),
        )
        self.product = Product(
            business_id=business_id,
            name="Lego Seti",
            category="Oyuncak",
            price=Decimal("199.00"),
            cost=Decimal("90.00"),
            stock=48,
            image_url="https://images.example.test/lego.jpg",
        )
        self.payload = CampaignRecommendationCreate.model_validate(
            {
                "product_id": str(self.product.id),
                "goals": [{"goal": "clear_stock", "priority": 1}],
            }
        )

    @staticmethod
    def _cv_result() -> dict:
        return {
            "algorithm_version": "heuristic-1.0.0",
            "photo_quality_score": 78,
            "light_score": 75,
            "sharpness_score": 80,
            "background_score": 85,
            "product_visibility_score": 90,
        }

    @staticmethod
    def _ml_result() -> dict:
        now = datetime.now(timezone.utc)
        return {
            "sales_potential": "Orta-Yüksek",
            "stock_risk": "Yüksek",
            "campaign_success_probability": 0.72,
            "baseline_expected_sales": 5,
            "campaign_expected_sales": 12,
            "suggested_goal": "clear_stock",
            "suggested_goal_confidence": 0.81,
            "campaign_candidates": [
                {
                    "campaign_start": (now + timedelta(hours=1)).isoformat(),
                    "campaign_end": (now + timedelta(days=2)).isoformat(),
                    "share_time": now.isoformat(),
                    "platform": "instagram",
                    "predicted_success_probability": 0.72,
                    "expected_sales": 12,
                }
            ],
        }

    def test_disabled_mode_is_explicit_preview_without_network(self) -> None:
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "disabled"),
            patch.object(self.analysis_service, "_post_json") as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload,
                self.product,
                self.business,
                image_url="https://api.example.test/signed-image",
            )

        provider.assert_not_called()
        self.assertIsNone(result.image_analysis)
        self.assertIsNone(result.ml_prediction)
        self.assertEqual("disabled", result.sources["image_analysis"])
        self.assertIn("ön izlemedir", result.warnings[0])

    def test_provider_redirects_are_rejected_before_credentials_can_move(self) -> None:
        from esnafos_backend.analysis_provider_client import RejectRedirects

        handler = RejectRedirects()
        original = Request(
            "https://provider.example.test/analyze",
            headers={"Authorization": "Bearer provider-secret"},
        )

        redirected = handler.redirect_request(
            original,
            None,
            302,
            "Found",
            {},
            "https://attacker.example.test/capture",
        )

        self.assertIsNone(redirected)

    def test_live_mode_validates_cv_then_sends_it_to_ml(self) -> None:
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "CV_SERVICE_URL", "https://cv.test/analyze"),
            patch.object(self.analysis_service, "ML_SERVICE_URL", "https://ml.test/predict"),
            patch.object(
                self.analysis_service,
                "_post_json",
                side_effect=[self._cv_result(), self._ml_result()],
            ) as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload,
                self.product,
                self.business,
                image_url="https://api.example.test/signed-image",
            )

        self.assertEqual(2, provider.call_count)
        cv_call, ml_call = provider.call_args_list
        self.assertEqual("https://cv.test/analyze", cv_call.kwargs["url"])
        self.assertEqual(str(self.product.id), cv_call.kwargs["payload"]["product"]["id"])
        self.assertEqual("https://ml.test/predict", ml_call.kwargs["url"])
        self.assertEqual(
            78.0,
            ml_call.kwargs["payload"]["image_analysis"]["photo_quality_score"],
        )
        self.assertIn("framing_score", ml_call.kwargs["payload"]["image_analysis"])
        self.assertEqual("provider", result.sources["image_analysis"])
        self.assertEqual("provider", result.sources["ml_prediction"])
        self.assertEqual("heuristic-1.0.0", result.model_versions["cv"])
        self.assertIsNotNone(result.ml_prediction)

    def test_invalid_cv_contract_blocks_ml_and_returns_preview_state(self) -> None:
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "CV_SERVICE_URL", "https://cv.test/analyze"),
            patch.object(
                self.analysis_service,
                "_post_json",
                return_value={"photo_quality_score": 101},
            ) as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload,
                self.product,
                self.business,
                image_url="https://api.example.test/signed-image",
            )

        self.assertEqual(1, provider.call_count)
        self.assertIsNone(result.image_analysis)
        self.assertIsNone(result.ml_prediction)
        self.assertEqual("provider_failed", result.sources["image_analysis"])
        self.assertEqual("blocked_by_image_analysis", result.sources["ml_prediction"])
        self.assertIn("ortak çıktı sözleşmesine uymadı", result.warnings[0])

    def test_cv_result_without_algorithm_version_fails_closed(self) -> None:
        missing_version = self._cv_result()
        missing_version.pop("algorithm_version")
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "cv_only"),
            patch.object(
                self.analysis_service,
                "_post_json",
                return_value=missing_version,
            ),
        ):
            result = self.analysis_service.resolve_product_image_analysis(
                self.product,
                self.analysis_mode.FAST,
                image_url="https://api.example.test/signed-image",
            )

        self.assertEqual("provider_failed", result.source)
        self.assertIsNone(result.image_analysis)
        self.assertEqual({}, result.model_versions)

    def test_cv_only_campaign_uses_cv_without_calling_ml(self) -> None:
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "cv_only"),
            patch.object(self.analysis_service, "CV_SERVICE_URL", "https://cv.test/analyze"),
            patch.object(
                self.analysis_service,
                "_post_json",
                return_value=self._cv_result(),
            ) as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload,
                self.product,
                self.business,
                image_url="https://api.example.test/signed-image",
            )

        self.assertEqual(1, provider.call_count)
        self.assertIsNotNone(result.image_analysis)
        self.assertIsNone(result.ml_prediction)
        self.assertEqual("provider", result.sources["image_analysis"])
        self.assertEqual("disabled", result.sources["ml_prediction"])
        self.assertIn("yalnızca ön izlemedir", result.warnings[0])

    def test_missing_product_image_never_calls_a_provider(self) -> None:
        self.product.image_url = None
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "_post_json") as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload, self.product, self.business
            )

        provider.assert_not_called()
        self.assertEqual("missing_product_image", result.sources["image_analysis"])
        self.assertEqual("blocked_by_image_analysis", result.sources["ml_prediction"])

    def test_external_catalog_image_url_is_never_forwarded_to_provider(self) -> None:
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "_post_json") as provider,
        ):
            result = self.analysis_service.resolve_campaign_analyses(
                self.payload, self.product, self.business
            )

        provider.assert_not_called()
        self.assertEqual("missing_product_image", result.sources["image_analysis"])
        self.assertIn("Güvenli biçimde", result.warnings[0])

    def test_detailed_product_analysis_requests_and_requires_extra_feature(self) -> None:
        detailed_result = {**self._cv_result(), "framing_score": 88}
        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "CV_SERVICE_URL", "https://cv.test/analyze"),
            patch.object(
                self.analysis_service,
                "_post_json",
                return_value=detailed_result,
            ) as provider,
        ):
            result = self.analysis_service.resolve_product_image_analysis(
                self.product,
                self.analysis_mode.DETAILED,
                image_url="https://api.example.test/signed-image",
            )

        self.assertEqual("provider", result.source)
        request = provider.call_args.kwargs["payload"]
        self.assertEqual("detailed", request["analysis_mode"])
        self.assertIn("framing_score", request["requested_features"])

        with (
            patch.object(self.analysis_service, "ANALYSIS_MODE", "providers"),
            patch.object(self.analysis_service, "CV_SERVICE_URL", "https://cv.test/analyze"),
            patch.object(
                self.analysis_service,
                "_post_json",
                return_value=self._cv_result(),
            ),
        ):
            incomplete = self.analysis_service.resolve_product_image_analysis(
                self.product,
                self.analysis_mode.DETAILED,
                image_url="https://api.example.test/signed-image",
            )
        self.assertEqual("provider_failed", incomplete.source)
        self.assertIn("kadraj", incomplete.warnings[0])


if __name__ == "__main__":
    unittest.main()
