"""Provider adapter tests without contacting external services."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException, Request

from esnafos_backend import abuse_service, captcha_service, config, delivery, security
from esnafos_backend.models import BusinessSubscription
from esnafos_backend.schemas import (
    CampaignPerformanceUpdate,
    ProductCreate,
    ProductUpdate,
)
from esnafos_backend.subscription_service import subscription_is_current


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def __enter__(self) -> _FakeResponse:  # noqa: PYI034 - Python 3.10 support
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


class SecurityAdapterTests(unittest.TestCase):
    def test_future_subscription_period_does_not_grant_early_access(self) -> None:
        now = datetime.now(timezone.utc)
        subscription = BusinessSubscription(
            business_id=uuid4(),
            plan_code="free",
            status="active",
            period_started_at=now + timedelta(minutes=1),
        )
        self.assertFalse(subscription_is_current(subscription, {"active"}, now=now))

    def test_database_integer_quantities_are_bounded_at_the_api_contract(self) -> None:
        too_large = 1_000_000_001
        with self.assertRaises(ValueError):
            ProductCreate(
                name="Ürün",
                category="Test",
                price=10,
                cost=5,
                stock=too_large,
            )
        with self.assertRaises(ValueError):
            ProductUpdate(stock=too_large)
        with self.assertRaises(ValueError):
            CampaignPerformanceUpdate(
                sold_quantity=too_large,
                realized_revenue=0,
            )

    def test_default_email_verification_url_tracks_public_web_url(self) -> None:
        self.assertEqual(
            f"{config.PUBLIC_WEB_URL}/verify-email",
            config.EMAIL_VERIFICATION_URL,
        )

    def test_public_view_and_request_size_limits_must_be_positive(self) -> None:
        with (
            patch.object(config, "PUBLIC_COUPON_VIEW_WINDOW_MINUTES", 0),
            patch.object(config, "PUBLIC_COUPON_VIEW_SOURCE_LIMIT", 0),
            patch.object(config, "MAX_REQUEST_BODY_BYTES", 0),
        ):
            combined = "\n".join(config.configuration_errors())
        self.assertIn("ESNAFOS_PUBLIC_COUPON_VIEW_WINDOW_MINUTES", combined)
        self.assertIn("ESNAFOS_PUBLIC_COUPON_VIEW_SOURCE_LIMIT", combined)
        self.assertIn("ESNAFOS_MAX_REQUEST_BODY_BYTES", combined)

    def test_proxy_headers_require_allowlist_and_ignore_untrusted_peers(self) -> None:
        with (
            patch.object(config, "TRUST_PROXY_HEADERS", True),
            patch.object(config, "TRUSTED_PROXY_IPS", frozenset()),
        ):
            self.assertIn(
                "ESNAFOS_TRUSTED_PROXY_IPS",
                "\n".join(config.configuration_errors()),
            )
        with patch.object(
            config,
            "TRUSTED_PROXY_IPS",
            frozenset({"not-a-network"}),
        ):
            self.assertIn(
                "geçersiz IP/CIDR",
                "\n".join(config.configuration_errors()),
            )

        def request_from(
            peer: str,
            *,
            forwarded_for: str | None = "198.51.100.25",
            cf_connecting_ip: str | None = None,
        ) -> Request:
            headers: list[tuple[bytes, bytes]] = []
            if forwarded_for is not None:
                headers.append(
                    (b"x-forwarded-for", forwarded_for.encode("ascii"))
                )
            if cf_connecting_ip is not None:
                headers.append(
                    (b"cf-connecting-ip", cf_connecting_ip.encode("ascii"))
                )
            return Request(
                {
                    "type": "http",
                    "method": "GET",
                    "path": "/",
                    "headers": headers,
                    "client": (peer, 12345),
                    "server": ("testserver", 80),
                    "scheme": "http",
                    "query_string": b"",
                }
            )

        with (
            patch.object(abuse_service, "TRUST_PROXY_HEADERS", True),
            patch.object(
                abuse_service,
                "TRUSTED_PROXY_IPS",
                frozenset({"10.0.0.0/8"}),
            ),
        ):
            self.assertEqual(
                "203.0.113.7",
                abuse_service.request_remote_ip(request_from("203.0.113.7")),
            )
            self.assertEqual(
                "198.51.100.25",
                abuse_service.request_remote_ip(request_from("10.0.0.8")),
            )
            self.assertEqual(
                "198.51.100.25",
                abuse_service.request_remote_ip(
                    request_from(
                        "10.0.0.8",
                        forwarded_for="203.0.113.99, 198.51.100.25",
                    )
                ),
            )
            self.assertEqual(
                "198.51.100.25",
                abuse_service.request_remote_ip(
                    request_from(
                        "10.0.0.8",
                        forwarded_for="203.0.113.99, 198.51.100.25, 10.0.0.7",
                    )
                ),
            )
            self.assertEqual(
                "10.0.0.8",
                abuse_service.request_remote_ip(
                    request_from(
                        "10.0.0.8",
                        forwarded_for="invalid-address",
                    )
                ),
            )
            self.assertEqual(
                "10.0.0.8",
                abuse_service.request_remote_ip(
                    request_from(
                        "10.0.0.8",
                        forwarded_for=None,
                        cf_connecting_ip="203.0.113.99",
                    )
                ),
            )
            self.assertEqual(
                "10.0.0.8",
                abuse_service.request_remote_ip(
                    request_from(
                        "10.0.0.8",
                        forwarded_for="10.0.0.5, 10.0.0.7",
                    )
                ),
            )

    def test_production_configuration_fails_closed_on_development_adapters(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(config, "DATABASE_URL", "sqlite:///production.db"),
            patch.object(config, "JWT_SECRET_KEY", config.DEFAULT_JWT_SECRET_KEY),
            patch.object(config, "VERIFICATION_DELIVERY_MODE", "development"),
            patch.object(config, "CAPTCHA_MODE", "development"),
            patch.object(config, "TURNSTILE_EXPECTED_HOSTNAMES", frozenset()),
            patch.object(config, "CORS_ALLOWED_ORIGINS", ("*",)),
        ):
            errors = config.configuration_errors()
            with self.assertRaises(RuntimeError):
                config.validate_runtime_configuration()
        combined = "\n".join(errors)
        self.assertIn("JWT", combined)
        self.assertIn("IDENTITY_HMAC_KEY", combined)
        self.assertIn("PostgreSQL", combined)
        self.assertIn("VERIFICATION_DELIVERY_MODE", combined)
        self.assertIn("Turnstile", combined)
        self.assertIn("CORS", combined)

    def test_production_database_validation_accepts_psycopg_url(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(
                config,
                "DATABASE_URL",
                "postgresql+psycopg://user@db.example.test/esnafos",
            ),
        ):
            database_errors = [
                error
                for error in config.configuration_errors()
                if "ESNAFOS_DATABASE_URL" in error
            ]
        self.assertEqual([], database_errors)

    def test_analysis_provider_configuration_rejects_unsafe_endpoints(self) -> None:
        with (
            patch.object(config, "ANALYSIS_MODE", "providers"),
            patch.object(config, "ML_SERVICE_URL", "not-a-url"),
            patch.object(config, "CV_SERVICE_URL", "https://user:pass@cv.example.test"),
        ):
            combined = "\n".join(config.configuration_errors())
        self.assertIn("ESNAFOS_ML_SERVICE_URL", combined)
        self.assertIn("ESNAFOS_CV_SERVICE_URL", combined)

    def test_production_analysis_providers_require_https_and_tokens(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(config, "ANALYSIS_MODE", "providers"),
            patch.object(config, "ML_SERVICE_URL", "http://ml.example.test/predict"),
            patch.object(config, "CV_SERVICE_URL", "http://cv.example.test/analyze"),
            patch.object(config, "ML_SERVICE_TOKEN", ""),
            patch.object(config, "CV_SERVICE_TOKEN", ""),
        ):
            combined = "\n".join(config.configuration_errors())
        self.assertIn("Production ML servis adresi HTTPS", combined)
        self.assertIn("Production CV servis adresi HTTPS", combined)
        self.assertIn("CV servisi için erişim anahtarı", combined)
        self.assertIn("ML servisi için ayrı erişim anahtarı", combined)

    def test_cv_only_configuration_does_not_require_ml_provider(self) -> None:
        with (
            patch.object(config, "ANALYSIS_MODE", "cv_only"),
            patch.object(config, "CV_SERVICE_URL", "http://127.0.0.1:8090/analyze"),
            patch.object(config, "ML_SERVICE_URL", ""),
        ):
            combined = "\n".join(config.configuration_errors())

        self.assertNotIn("ESNAFOS_CV_SERVICE_URL", combined)
        self.assertNotIn("ESNAFOS_ML_SERVICE_URL", combined)

    def test_production_cv_only_requires_secure_cv_provider(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(config, "ANALYSIS_MODE", "cv_only"),
            patch.object(config, "CV_SERVICE_URL", "http://cv.example.test/analyze"),
            patch.object(config, "CV_SERVICE_TOKEN", ""),
            patch.object(config, "ML_SERVICE_URL", ""),
            patch.object(config, "ML_SERVICE_TOKEN", ""),
        ):
            combined = "\n".join(config.configuration_errors())

        self.assertIn("Production CV servis adresi HTTPS", combined)
        self.assertIn("CV servisi için erişim anahtarı", combined)
        self.assertNotIn("Production ML servis adresi HTTPS", combined)
        self.assertNotIn("ML servisi için ayrı erişim anahtarı", combined)

    def test_development_adapters_refuse_to_bypass_in_production(self) -> None:
        with (
            patch.object(captcha_service, "APP_ENVIRONMENT", "production"),
            patch.object(captcha_service, "CAPTCHA_MODE", "development"),
            self.assertRaises(HTTPException) as captcha_context,
        ):
            captcha_service.verify_captcha(None, "127.0.0.1", required=False)
        with (
            patch.object(delivery, "APP_ENVIRONMENT", "production"),
            patch.object(delivery, "VERIFICATION_DELIVERY_MODE", "development"),
            self.assertRaises(HTTPException) as delivery_context,
        ):
            delivery.deliver_verification("email", "user@example.com", "secret")
        self.assertEqual(503, captcha_context.exception.status_code)
        self.assertEqual(503, delivery_context.exception.status_code)

    def test_phone_identity_hash_is_independent_from_jwt_rotation(self) -> None:
        phone = "+905551234567"
        with (
            patch.object(security, "IDENTITY_HMAC_KEY", "i" * 32),
            patch.object(security, "JWT_SECRET_KEY", "first-jwt-key"),
        ):
            first = security.hash_phone_identity(phone)
            first_claim = security.hash_phone_claim(phone)
        with (
            patch.object(security, "IDENTITY_HMAC_KEY", "i" * 32),
            patch.object(security, "JWT_SECRET_KEY", "rotated-jwt-key"),
        ):
            rotated = security.hash_phone_identity(phone)
            rotated_claim = security.hash_phone_claim(phone)
        with patch.object(security, "IDENTITY_HMAC_KEY", "j" * 32):
            different_identity_key = security.hash_phone_identity(phone)

        self.assertEqual(first, rotated)
        self.assertEqual(first_claim, rotated_claim)
        self.assertNotEqual(first, different_identity_key)

    def test_production_rejects_documented_jwt_placeholder_and_sqlite(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(config, "JWT_SECRET_KEY", "replace-with-a-long-random-secret"),
            patch.object(config, "IDENTITY_HMAC_KEY", "k" * 32),
            patch.object(config, "DATABASE_URL", "sqlite:///production.db"),
        ):
            combined = "\n".join(config.configuration_errors())
        self.assertIn("ESNAFOS_JWT_SECRET_KEY", combined)
        self.assertIn("postgresql+psycopg://", combined)

    def test_production_rejects_whitespace_only_secret_keys(self) -> None:
        with (
            patch.object(config, "APP_ENVIRONMENT", "production"),
            patch.object(config, "JWT_SECRET_KEY", " " * 32),
            patch.object(config, "IDENTITY_HMAC_KEY", " " * 40),
        ):
            combined = "\n".join(config.configuration_errors())
        self.assertIn("ESNAFOS_JWT_SECRET_KEY", combined)
        self.assertIn("ESNAFOS_IDENTITY_HMAC_KEY", combined)

    def test_public_urls_must_be_origin_only(self) -> None:
        invalid_values = (
            "https://user@example.test",
            "https://example.test/base",
            "https://example.test?source=test",
            "https://example.test#fragment",
        )
        for invalid in invalid_values:
            with self.subTest(invalid=invalid), patch.object(
                config,
                "PUBLIC_API_URL",
                invalid,
            ):
                combined = "\n".join(config.configuration_errors())
                self.assertIn("ESNAFOS_PUBLIC_API_URL", combined)

    def test_netgsm_otp_uses_basic_auth_and_domestic_number(self) -> None:
        captured: dict[str, object] = {}

        def fake_urlopen(request: object, timeout: float) -> _FakeResponse:
            captured["request"] = request
            captured["timeout"] = timeout
            return _FakeResponse({"code": "00", "description": "success"})

        with (
            patch.object(delivery, "VERIFICATION_DELIVERY_MODE", "providers"),
            patch.object(delivery, "NETGSM_USERCODE", "8500000000"),
            patch.object(delivery, "NETGSM_PASSWORD", "secret"),
            patch.object(delivery, "NETGSM_HEADER", "ESNAFOS"),
            patch.object(delivery, "urlopen", side_effect=fake_urlopen),
        ):
            exposed = delivery.deliver_verification(
                "phone", "+905551234567", "123456"
            )

        request = captured["request"]
        body = json.loads(request.data.decode("utf-8"))  # type: ignore[attr-defined]
        self.assertIsNone(exposed)
        self.assertEqual("5551234567", body["no"])
        self.assertEqual("123456", body["msg"].rsplit(" ", 1)[-1])
        self.assertTrue(request.headers["Authorization"].startswith("Basic "))  # type: ignore[attr-defined]

    def test_turnstile_success_and_hostname_check(self) -> None:
        response = _FakeResponse(
            {
                "success": True,
                "hostname": "app.esnafos.test",
                "action": "register",
            }
        )
        with (
            patch.object(captcha_service, "CAPTCHA_MODE", "always"),
            patch.object(captcha_service, "TURNSTILE_SECRET_KEY", "secret"),
            patch.object(
                captcha_service,
                "TURNSTILE_EXPECTED_HOSTNAMES",
                frozenset({"app.esnafos.test"}),
            ),
            patch.object(captcha_service, "urlopen", return_value=response),
        ):
            captcha_service.verify_captcha("token", "127.0.0.1", required=True)

    def test_turnstile_rejects_wrong_action(self) -> None:
        response = _FakeResponse(
            {
                "success": True,
                "hostname": "app.esnafos.test",
                "action": "login",
            }
        )
        with (
            patch.object(captcha_service, "CAPTCHA_MODE", "always"),
            patch.object(captcha_service, "TURNSTILE_SECRET_KEY", "secret"),
            patch.object(
                captcha_service,
                "TURNSTILE_EXPECTED_HOSTNAMES",
                frozenset({"app.esnafos.test"}),
            ),
            patch.object(captcha_service, "TURNSTILE_EXPECTED_ACTION", "register"),
            patch.object(captcha_service, "urlopen", return_value=response),
            self.assertRaises(HTTPException) as context,
        ):
            captcha_service.verify_captcha("token", "127.0.0.1", required=True)
        self.assertEqual(400, context.exception.status_code)

    def test_netgsm_rejects_landline_without_network_call(self) -> None:
        with (
            patch.object(delivery, "VERIFICATION_DELIVERY_MODE", "providers"),
            patch.object(delivery, "NETGSM_USERCODE", "8500000000"),
            patch.object(delivery, "NETGSM_PASSWORD", "secret"),
            patch.object(delivery, "NETGSM_HEADER", "ESNAFOS"),
            patch.object(delivery, "urlopen") as network_call,
            self.assertRaises(HTTPException) as context,
        ):
            delivery.deliver_verification("phone", "+903121234567", "123456")
        self.assertEqual(422, context.exception.status_code)
        network_call.assert_not_called()

    def test_turnstile_token_is_required_in_always_mode(self) -> None:
        with (
            patch.object(captcha_service, "CAPTCHA_MODE", "always"),
            self.assertRaises(HTTPException) as context,
        ):
            captcha_service.verify_captcha(None, "127.0.0.1", required=False)
        self.assertEqual(428, context.exception.status_code)


if __name__ == "__main__":
    unittest.main()
