from __future__ import annotations

import secrets
import socket
import threading
import time
import unittest
from decimal import Decimal
from unittest.mock import patch

import uvicorn
from esnafos_backend import analysis_service
from esnafos_backend.models import Product
from esnafos_backend.schemas import AnalysisMode
from esnafos_cv.api import create_app
from esnafos_cv.config import Settings
from PIL import Image, ImageDraw


class CvBackendIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.token = secrets.token_urlsafe(32)
        settings = Settings(
            bearer_token=cls.token,
            allowed_image_hosts=("backend.test",),
        )

        def image_loader(_image_url: str, _settings: Settings) -> Image.Image:
            image = Image.new("RGB", (240, 240), (245, 245, 245))
            ImageDraw.Draw(image).rectangle(
                (60, 45, 180, 195),
                fill=(40, 60, 120),
            )
            return image

        app = create_app(settings, image_loader)
        cls.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        cls.socket.bind(("127.0.0.1", 0))
        cls.socket.listen(5)
        cls.port = cls.socket.getsockname()[1]
        cls.server = uvicorn.Server(
            uvicorn.Config(app, log_level="critical", lifespan="off")
        )
        cls.thread = threading.Thread(
            target=cls.server.run,
            kwargs={"sockets": [cls.socket]},
            daemon=True,
        )
        cls.thread.start()

        deadline = time.monotonic() + 5
        while not cls.server.started and time.monotonic() < deadline:
            time.sleep(0.01)
        if not cls.server.started:
            cls.server.should_exit = True
            cls.thread.join(timeout=1)
            cls.socket.close()
            raise RuntimeError("CV entegrasyon test sunucusu başlatılamadı.")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.socket.close()
        if cls.thread.is_alive():
            raise RuntimeError("CV entegrasyon test sunucusu durdurulamadı.")

    def setUp(self) -> None:
        self.product = Product(
            name="Lego Seti",
            category="Oyuncak",
            price=Decimal("199.00"),
            cost=Decimal("90.00"),
            stock=48,
        )
        self.provider_url = f"http://127.0.0.1:{self.port}/analyze"
        self.image_url = "http://backend.test/api/v1/provider-images/signed"

    def _resolve(self, mode: AnalysisMode, token: str | None = None):
        with (
            patch.object(analysis_service, "ANALYSIS_MODE", "cv_only"),
            patch.object(analysis_service, "CV_SERVICE_URL", self.provider_url),
            patch.object(
                analysis_service,
                "CV_SERVICE_TOKEN",
                self.token if token is None else token,
            ),
        ):
            return analysis_service.resolve_product_image_analysis(
                self.product,
                mode,
                image_url=self.image_url,
            )

    def test_fast_and_detailed_modes_cross_real_http_boundary(self) -> None:
        fast = self._resolve(AnalysisMode.FAST)
        detailed = self._resolve(AnalysisMode.DETAILED)

        self.assertEqual("provider", fast.source)
        self.assertIsNotNone(fast.image_analysis)
        self.assertIsNone(fast.image_analysis.framing_score)
        self.assertEqual("provider", detailed.source)
        self.assertIsNotNone(detailed.image_analysis)
        self.assertIsNotNone(detailed.image_analysis.framing_score)

    def test_invalid_provider_token_fails_closed(self) -> None:
        result = self._resolve(AnalysisMode.FAST, token="invalid-token")

        self.assertEqual("provider_failed", result.source)
        self.assertIsNone(result.image_analysis)
        self.assertIn("ulaşılamadı", result.warnings[0])


if __name__ == "__main__":
    unittest.main()
