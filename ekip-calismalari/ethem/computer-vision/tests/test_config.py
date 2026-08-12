from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from esnafos_cv.config import Settings, canonical_origin


class SettingsTests(unittest.TestCase):
    def test_legacy_host_constructor_remains_ready_for_local_integration(self):
        settings = Settings(
            bearer_token="x" * 32,
            allowed_image_hosts=("backend.test",),
        )

        self.assertTrue(settings.is_ready)
        self.assertEqual((), settings.configuration_errors)

    def test_strict_origin_configuration_includes_scheme_and_port(self):
        settings = Settings(
            bearer_token="x" * 32,
            allowed_image_hosts=(),
            allowed_image_origins=("https://backend.test:8443",),
        )

        self.assertTrue(settings.is_ready)
        self.assertEqual(
            "https://backend.test:8443",
            canonical_origin("https://BACKEND.test:8443/"),
        )

    def test_invalid_host_origin_and_path_configuration_is_not_ready(self):
        settings = Settings(
            bearer_token="short",
            allowed_image_hosts=("https://backend.test",),
            allowed_image_origins=("https://user:pass@backend.test",),
            allowed_image_path_prefixes=("api/v1/provider-images",),
        )

        self.assertFalse(settings.is_ready)
        self.assertGreaterEqual(len(settings.configuration_errors), 4)

    def test_malformed_origin_is_reported_without_raising(self):
        settings = Settings(
            bearer_token="x" * 32,
            allowed_image_hosts=(),
            allowed_image_origins=("https://[invalid",),
        )

        self.assertFalse(settings.is_ready)
        self.assertIsNone(canonical_origin("https://[invalid"))

    def test_invalid_numeric_configuration_is_not_ready(self):
        settings = Settings(
            bearer_token="x" * 32,
            allowed_image_hosts=("backend.test",),
            min_image_width=0,
            max_image_aspect_ratio=float("nan"),
            max_concurrent_analyses=0,
        )

        self.assertFalse(settings.is_ready)

    def test_from_env_parses_strict_network_and_resource_limits(self):
        environment = {
            "ESNAFOS_CV_BEARER_TOKEN": "x" * 32,
            "ESNAFOS_CV_ALLOWED_IMAGE_ORIGINS": (
                "https://backend.test:8443"
            ),
            "ESNAFOS_CV_ALLOWED_IMAGE_PATH_PREFIXES": (
                "/api/v1/provider-images/"
            ),
            "ESNAFOS_CV_IMAGE_TIMEOUT_SECONDS": "2.5",
            "ESNAFOS_CV_MAX_IMAGE_BYTES": "5000000",
            "ESNAFOS_CV_MAX_IMAGE_PIXELS": "20000000",
            "ESNAFOS_CV_MIN_IMAGE_WIDTH": "80",
            "ESNAFOS_CV_MIN_IMAGE_HEIGHT": "70",
            "ESNAFOS_CV_MAX_IMAGE_ASPECT_RATIO": "8",
            "ESNAFOS_CV_MAX_CONCURRENT_ANALYSES": "3",
        }
        with patch.dict(os.environ, environment, clear=True):
            settings = Settings.from_env()

        self.assertTrue(settings.is_ready)
        self.assertEqual((), settings.allowed_image_hosts)
        self.assertEqual(
            ("https://backend.test:8443",),
            settings.allowed_image_origins,
        )
        self.assertEqual(2.5, settings.image_timeout_seconds)
        self.assertEqual(3, settings.max_concurrent_analyses)

    def test_from_env_rejects_non_finite_numbers(self):
        with patch.dict(
            os.environ,
            {"ESNAFOS_CV_IMAGE_TIMEOUT_SECONDS": "nan"},
            clear=True,
        ), self.assertRaises(ValueError):
            Settings.from_env()


if __name__ == "__main__":
    unittest.main()
