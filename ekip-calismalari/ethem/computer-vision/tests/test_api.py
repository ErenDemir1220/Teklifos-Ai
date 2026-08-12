from __future__ import annotations

import secrets
import unittest
from uuid import uuid4

from esnafos_cv.api import create_app
from esnafos_cv.config import Settings
from esnafos_cv.image_fetcher import ImageFetchError
from esnafos_cv.version import ALGORITHM_VERSION
from fastapi.testclient import TestClient
from PIL import Image

TOKEN = secrets.token_urlsafe(32)


def payload(mode: str = "fast") -> dict:
    features = [
        "photo_quality_score",
        "light_score",
        "sharpness_score",
        "background_score",
        "product_visibility_score",
    ]
    if mode == "detailed":
        features.append("framing_score")
    return {
        "contract_version": "1.0",
        "request_id": str(uuid4()),
        "analysis_mode": mode,
        "requested_features": features,
        "product": {
            "id": str(uuid4()),
            "name": "Lego Seti",
            "category": "Oyuncak",
            "image_url": (
                "http://backend.test/api/v1/provider-images/signed"
            ),
        },
    }


class ApiTests(unittest.TestCase):
    def setUp(self):
        settings = Settings(
            bearer_token=TOKEN,
            allowed_image_hosts=("backend.test",),
            max_concurrent_analyses=1,
        )
        self.loaded_urls: list[str] = []

        def image_loader(image_url: str, _settings: Settings) -> Image.Image:
            self.loaded_urls.append(image_url)
            return Image.new("RGB", (120, 120), (140, 140, 140))

        self.app = create_app(settings, image_loader)
        self.client = TestClient(self.app)

    def test_health_reports_ready_service(self):
        response = self.client.get("/health")

        self.assertEqual(200, response.status_code)
        self.assertEqual("ok", response.json()["status"])

    def test_analyze_requires_bearer_token(self):
        response = self.client.post("/analyze", json=payload())

        self.assertEqual(401, response.status_code)
        self.assertEqual([], self.loaded_urls)

    def test_fast_analysis_matches_backend_contract(self):
        response = self.client.post(
            "/analyze",
            json=payload(),
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(
            {
                "photo_quality_score",
                "algorithm_version",
                "light_score",
                "sharpness_score",
                "background_score",
                "product_visibility_score",
                "framing_score",
            },
            set(response.json()),
        )
        self.assertIsNone(response.json()["framing_score"])
        self.assertEqual(
            ALGORITHM_VERSION,
            response.json()["algorithm_version"],
        )

    def test_detailed_analysis_returns_framing(self):
        response = self.client.post(
            "/analyze",
            json=payload("detailed"),
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(200, response.status_code, response.text)
        self.assertIsNotNone(response.json()["framing_score"])

    def test_unknown_request_field_is_rejected(self):
        request = payload()
        request["unexpected"] = True

        response = self.client.post(
            "/analyze",
            json=request,
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(422, response.status_code)

    def test_detailed_request_requires_framing_feature(self):
        request = payload("detailed")
        request["requested_features"].remove("framing_score")

        response = self.client.post(
            "/analyze",
            json=request,
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(422, response.status_code)
        self.assertEqual([], self.loaded_urls)

    def test_fast_request_rejects_unrequested_framing_work(self):
        request = payload("fast")
        request["requested_features"].append("framing_score")

        response = self.client.post(
            "/analyze",
            json=request,
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(422, response.status_code)
        self.assertEqual([], self.loaded_urls)

    def test_image_fetch_failure_is_not_replaced_with_fake_scores(self):
        settings = Settings(
            bearer_token=TOKEN,
            allowed_image_hosts=("backend.test",),
        )

        def failing_loader(_image_url: str, _settings: Settings) -> Image.Image:
            raise ImageFetchError("Görsel alınamadı.")

        client = TestClient(create_app(settings, failing_loader))
        response = client.post(
            "/analyze",
            json=payload(),
            headers={"Authorization": f"Bearer {TOKEN}"},
        )

        self.assertEqual(502, response.status_code)
        self.assertIn("Görsel alınamadı", response.text)

    def test_unconfigured_service_fails_closed(self):
        client = TestClient(
            create_app(
                Settings(bearer_token="", allowed_image_hosts=()),
                lambda _url, _settings: Image.new("RGB", (10, 10)),
            )
        )

        self.assertEqual(
            "configuration_required",
            client.get("/health").json()["status"],
        )
        response = client.post(
            "/analyze",
            json=payload(),
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        self.assertEqual(503, response.status_code)

    def test_invalid_concurrency_configuration_does_not_crash_startup(self):
        client = TestClient(
            create_app(
                Settings(
                    bearer_token=TOKEN,
                    allowed_image_hosts=("backend.test",),
                    max_concurrent_analyses=0,
                )
            )
        )

        response = client.get("/health")

        self.assertEqual(200, response.status_code)
        self.assertEqual("configuration_required", response.json()["status"])

    def test_busy_service_fails_fast_without_loading_an_image(self):
        acquired = self.app.state.analysis_slots.acquire(blocking=False)
        self.assertTrue(acquired)
        try:
            response = self.client.post(
                "/analyze",
                json=payload(),
                headers={"Authorization": f"Bearer {TOKEN}"},
            )
        finally:
            self.app.state.analysis_slots.release()

        self.assertEqual(503, response.status_code)
        self.assertEqual("1", response.headers["Retry-After"])
        self.assertEqual([], self.loaded_urls)


if __name__ == "__main__":
    unittest.main()
