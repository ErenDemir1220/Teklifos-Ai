"""Registration, authentication, workspace, and product API tests."""

from __future__ import annotations

import json
import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

TEMP_DIR = tempfile.TemporaryDirectory()
TEST_DATABASE_URL = os.getenv("ESNAFOS_TEST_DATABASE_URL", "").strip()
os.environ["ESNAFOS_DATABASE_URL"] = TEST_DATABASE_URL or (
    "sqlite:///" + (Path(TEMP_DIR.name) / "test-esnafos.db").as_posix()
)
os.environ["ESNAFOS_JWT_SECRET_KEY"] = "test-secret-key-with-enough-randomness"
os.environ["ESNAFOS_REGISTRATION_IP_CAPTCHA_THRESHOLD"] = "1000"
os.environ["ESNAFOS_REGISTRATION_IP_HARD_LIMIT"] = "1001"
os.environ["ESNAFOS_REGISTRATION_DEVICE_CAPTCHA_THRESHOLD"] = "1000"
os.environ["ESNAFOS_REGISTRATION_DEVICE_HARD_LIMIT"] = "1001"
os.environ["ESNAFOS_DISPOSABLE_EMAIL_DOMAINS"] = "mailinator.com"
os.environ["ESNAFOS_PRODUCT_IMAGE_STORAGE_ROOT"] = str(
    Path(TEMP_DIR.name) / "product-images"
)

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from esnafos_backend import (
    abuse_service,
    analysis_lifecycle,
    file_cleanup_service,
    image_storage,
    privacy_service,
    verification_service,
)
from esnafos_backend import (
    main as backend_main,
)
from esnafos_backend.analysis_service import (
    CampaignAnalysisResolution,
    ProductImageAnalysisResolution,
)
from esnafos_backend.campaign_publication import (
    effective_publication_status,
)
from esnafos_backend.database import engine
from esnafos_backend.image_storage import (
    provider_image_url,
    provider_request_image_url,
    provider_signature_is_valid,
    stored_image_path,
)
from esnafos_backend.main import app
from esnafos_backend.models import (
    ActivityLog,
    AnalysisRun,
    AnalysisUsageLedger,
    Business,
    BusinessMembership,
    BusinessSubscription,
    Campaign,
    CampaignAnalysisLink,
    CampaignRedemptionRequest,
    FileCleanupTask,
    FreeTrialClaim,
    ModelTrainingConsentEvent,
    PlanDefinition,
    Product,
    ProductCreationRequest,
    ProductImageVersion,
    PublicCouponView,
    RegistrationAttempt,
    TeamInvitation,
    UsageEvent,
    UserAccount,
    VerificationChallenge,
    VerifiedPhoneIdentity,
)
from esnafos_backend.routers import campaigns as campaign_router
from esnafos_backend.routers import privacy as privacy_router
from esnafos_backend.routers import products as product_router
from esnafos_backend.routers import public_coupons as public_coupon_router
from esnafos_backend.schemas import (
    CampaignImageAnalysisInput,
    CampaignMLPredictionInput,
)
from esnafos_backend.seed import seed_plans
from esnafos_backend.teklifos.dashboard_service import read_dashboard_summary
from esnafos_backend.teklifos.demo_seed import seed_demo_workspace
from esnafos_backend.teklifos.models import (
    Appointment,
    Customer,
    Estimation,
    ImageAssessment,
    Quotation,
    RequestImage,
    ServiceCatalogItem,
    ServiceRequest,
    TeklifosIdempotencyRecord,
)
from esnafos_backend.teklifos.routers import request_images as request_image_router
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from PIL import Image
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session, SQLModel, select


class AuthAndProductApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_context.__exit__(None, None, None)
        engine.dispose()
        TEMP_DIR.cleanup()

    def _unique_email(self, prefix: str) -> str:
        return f"{prefix}-{uuid4().hex[:8]}@example.com"

    def _unique_phone(self) -> str:
        return f"+90555{uuid4().int % 10_000_000:07d}"

    def _register_business(
        self, prefix: str = "owner", phone_number: str | None = None
    ) -> dict:
        response = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self._unique_email(prefix),
                "password": "StrongPass123!",
                "display_name": "Test İşletme Sahibi",
                "registration_type": "business",
                "business_name": f"{prefix.title()} İşletmesi",
                "business_sector": "Perakende",
                "business_city": "Ankara",
                "phone_number": phone_number or self._unique_phone(),
            },
        )
        self.assertEqual(201, response.status_code, response.text)
        return response.json()

    def _verify_channel(self, registration: dict, channel: str) -> dict:
        headers = {"Authorization": f"Bearer {registration['access_token']}"}
        requested = self.client.post(
            f"/api/v1/auth/verification/{channel}/request", headers=headers
        )
        self.assertEqual(200, requested.status_code, requested.text)
        confirmed = self.client.post(
            f"/api/v1/auth/verification/{channel}/confirm",
            headers=headers,
            json={"secret": requested.json()["development_secret"]},
        )
        self.assertEqual(200, confirmed.status_code, confirmed.text)
        return confirmed.json()

    def _register_individual(self, prefix: str = "individual") -> dict:
        response = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self._unique_email(prefix),
                "password": "StrongPass123!",
                "display_name": "Test Ekip Üyesi",
                "registration_type": "individual",
                "business_name": None,
            },
        )
        self.assertEqual(201, response.status_code, response.text)
        return response.json()

    @staticmethod
    def _headers(registration: dict) -> dict[str, str]:
        workspace_id = registration["account"]["workspaces"][0]["id"]
        return {
            "Authorization": f"Bearer {registration['access_token']}",
            "X-Business-ID": workspace_id,
        }

    def _create_lego_product(
        self,
        registration: dict,
        *,
        cost: int = 90,
        profit_target_percentage: int | None = None,
    ) -> dict:
        response = self.client.post(
            "/api/v1/products",
            headers=self._headers(registration),
            json={
                "name": "Lego Seti",
                "category": "Oyuncak / Yapı Seti",
                "price": 199,
                "cost": cost,
                "stock": 48,
                "profit_target_percentage": profit_target_percentage,
            },
        )
        self.assertEqual(201, response.status_code, response.text)
        return response.json()

    @staticmethod
    def _service_request_payload(customer_id: str) -> dict:
        return {
            "customer_id": customer_id,
            "device_type": "SMARTPHONE",
            "brand": "Apple",
            "model": "iPhone 11",
            "serial_number": None,
            "fault_category": "SCREEN_DAMAGE",
            "customer_description": "Ekran düştükten sonra görüntü vermiyor.",
            "device_operational": True,
            "touchscreen_operational": False,
            "charging_operational": True,
            "data_loss_risk": False,
            "liquid_contact": False,
            "battery_swelling": False,
            "overheating": False,
            "burning_smell": False,
            "electrical_hazard": False,
            "damage_visible_by_user": True,
            "preferred_date": (datetime.now(timezone.utc) + timedelta(days=2))
            .date()
            .isoformat(),
            "preferred_time": "14:30:00",
            "urgent_requested": False,
        }

    @staticmethod
    def _image_bytes(
        image_format: str = "JPEG",
        *,
        color: tuple[int, int, int] = (20, 120, 220),
        size: tuple[int, int] = (96, 72),
    ) -> bytes:
        output = BytesIO()
        Image.new("RGB", size, color).save(output, format=image_format)
        return output.getvalue()

    def _create_service_request_for_owner(
        self,
        owner: dict,
        prefix: str,
        *,
        payload_overrides: dict | None = None,
    ) -> dict:
        headers = self._headers(owner)
        customer = self.client.post(
            "/api/v1/customers",
            headers={**headers, "Idempotency-Key": f"{prefix}-customer-0001"},
            json={
                "full_name": "Görsel Test Müşterisi",
                "phone": self._unique_phone(),
                "email": None,
                "notes": None,
            },
        )
        self.assertEqual(201, customer.status_code, customer.text)
        payload = self._service_request_payload(customer.json()["id"])
        payload.update(payload_overrides or {})
        request = self.client.post(
            "/api/v1/service-requests",
            headers={**headers, "Idempotency-Key": f"{prefix}-request-0001"},
            json=payload,
        )
        self.assertEqual(201, request.status_code, request.text)
        return request.json()

    def _approve_service_request(
        self,
        owner: dict,
        request: dict,
        prefix: str,
    ) -> dict:
        headers = self._headers(owner)
        analyzed = self.client.post(
            f"/api/v1/service-requests/{request['id']}/analyze",
            headers={**headers, "Idempotency-Key": f"{prefix}-analysis-0001"},
        )
        self.assertEqual(201, analyzed.status_code, analyzed.text)
        quotation = self.client.post(
            f"/api/v1/service-requests/{request['id']}/quotations",
            headers={**headers, "Idempotency-Key": f"{prefix}-quotation-0001"},
            json={"estimation_id": analyzed.json()["id"]},
        )
        self.assertEqual(201, quotation.status_code, quotation.text)
        waiting = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "WAITING_CUSTOMER_APPROVAL"},
        )
        self.assertEqual(200, waiting.status_code, waiting.text)
        approved = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "APPROVED"},
        )
        self.assertEqual(200, approved.status_code, approved.text)
        return approved.json()

    @staticmethod
    def _campaign_payload(product_id: str) -> dict:
        now = datetime.now(timezone.utc)
        return {
            "product_id": product_id,
            "profit_target_percentage": None,
            "max_automatic_discount_percentage": None,
            "goals": [
                {"goal": "clear_stock", "priority": 1},
                {"goal": "maximize_profit", "priority": 2},
                {"goal": "increase_sales", "priority": 3},
            ],
            "manual_discount": None,
            "image_analysis": {
                "photo_quality_score": 78,
                "light_score": 75,
                "sharpness_score": 80,
                "background_score": 85,
                "product_visibility_score": 90,
            },
            "ml_prediction": {
                "sales_potential": "Orta-Yüksek",
                "stock_risk": "Yüksek",
                "campaign_success_probability": 0.72,
                "baseline_expected_sales": 5,
                "campaign_expected_sales": 12,
                "suggested_goal": "clear_stock",
                "suggested_goal_confidence": 0.81,
                "campaign_candidates": [
                    {
                        "campaign_start": (now - timedelta(hours=1)).isoformat(),
                        "campaign_end": (now + timedelta(days=2)).isoformat(),
                        "share_time": (now - timedelta(hours=2)).isoformat(),
                        "platform": "instagram",
                        "predicted_success_probability": 0.72,
                        "expected_sales": 12,
                    }
                ],
            },
            "demo_mode": True,
        }

    def test_campaign_recommendation_requires_verified_ai_access(self) -> None:
        registration = self._register_business("campaign-unverified")
        product = self._create_lego_product(registration)

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=self._campaign_payload(product["id"]),
        )

        self.assertEqual(403, response.status_code, response.text)

    def test_campaign_endpoint_persists_main_alternatives_and_usage(self) -> None:
        registration = self._register_business("campaign-ready")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )

        self.assertEqual(200, response.status_code, response.text)
        body = response.json()
        self.assertEqual("recommended", body["status"])
        self.assertIsNotNone(body["campaign_id"])
        self.assertEqual(30, body["system_recommendation"]["discount"]["value"])
        self.assertEqual(2, len(body["alternative_recommendations"]))
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(1, usage.json()["campaign_recommendations"]["used"])
        self.assertEqual(0, usage.json()["image_analyses"]["used"])
        with Session(engine) as session:
            run = session.get(AnalysisRun, UUID(body["analysis_run_id"]))
            self.assertIsNotNone(run)
            ledger = session.exec(
                select(AnalysisUsageLedger).where(
                    AnalysisUsageLedger.analysis_run_id == run.id
                )
            ).one()
            link = session.exec(
                select(CampaignAnalysisLink).where(
                    CampaignAnalysisLink.analysis_run_id == run.id
                )
            ).one()
        self.assertEqual("campaign", run.trigger_source)
        self.assertEqual("completed", run.status)
        self.assertEqual(0, ledger.charged_quantity)
        self.assertEqual(UUID(body["campaign_id"]), link.campaign_id)

    def test_campaign_http_response_matches_versioned_json_contract(self) -> None:
        registration = self._register_business("campaign-contract")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=self._campaign_payload(product["id"]),
        )
        preview_payload = self._campaign_payload(product["id"])
        preview_payload["ml_prediction"] = None
        preview = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=preview_payload,
        )

        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(200, preview.status_code, preview.text)
        schema_path = (
            Path(__file__).resolve().parents[2]
            / "integration"
            / "api-contracts"
            / "campaign-output.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )
        for result in (response, preview):
            errors = sorted(
                validator.iter_errors(result.json()),
                key=lambda error: tuple(str(part) for part in error.path),
            )
            self.assertEqual([], [error.message for error in errors])
        openapi_schema = self.client.get("/openapi.json").json()
        response_schema = openapi_schema["paths"][
            "/api/v1/campaigns/recommend"
        ]["post"]["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertTrue(
            response_schema["$ref"].endswith("/CampaignRecommendationRead")
        )

    def test_campaign_recommendation_idempotency_replays_without_extra_quota(self) -> None:
        registration = self._register_business("campaign-idempotent")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = {
            **self._headers(registration),
            "Idempotency-Key": "campaign-network-retry-0001",
        }
        first_payload = self._campaign_payload(product["id"])
        second_payload = self._campaign_payload(product["id"])

        first = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=first_payload
        )
        replay = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=second_payload
        )

        self.assertEqual(200, first.status_code, first.text)
        self.assertEqual(200, replay.status_code, replay.text)
        self.assertEqual(first.json()["campaign_id"], replay.json()["campaign_id"])
        usage = self.client.get("/api/v1/account/usage", headers=headers).json()
        self.assertEqual(1, usage["campaign_recommendations"]["used"])
        self.assertEqual(0, usage["image_analyses"]["used"])
        with Session(engine) as session:
            count = session.exec(
                select(func.count()).select_from(Campaign).where(
                    Campaign.business_id
                    == UUID(registration["account"]["workspaces"][0]["id"])
                )
            ).one()
        self.assertEqual(1, count)

        changed_payload = self._campaign_payload(product["id"])
        changed_payload["profit_target_percentage"] = 15
        conflict = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=changed_payload
        )
        self.assertEqual(409, conflict.status_code, conflict.text)
        updated = self.client.patch(
            f"/api/v1/products/{product['id']}",
            headers=headers,
            json={"stock": 47},
        )
        self.assertEqual(200, updated.status_code, updated.text)
        stale_snapshot = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )
        self.assertEqual(409, stale_snapshot.status_code, stale_snapshot.text)
        with Session(engine) as session:
            campaign = session.exec(
                select(Campaign).where(Campaign.product_id == UUID(product["id"]))
            ).one()
            self.assertEqual("recommended", campaign.status)
            self.assertFalse(campaign.owner_override)
            self.assertEqual(2, len(campaign.decision_details["alternative_recommendations"]))
            self.assertIn("_engine_input", campaign.decision_details)

    def test_campaign_history_hides_internal_engine_input(self) -> None:
        registration = self._register_business("campaign-history")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )

        history = self.client.get("/api/v1/campaigns", headers=headers)

        self.assertEqual(200, history.status_code, history.text)
        self.assertEqual(1, len(history.json()))
        item = history.json()[0]
        self.assertEqual(created.json()["campaign_id"], item["id"])
        self.assertEqual("Lego Seti", item["product_name"])
        self.assertNotIn("_engine_input", item["decision_details"])
        self.assertEqual(
            422,
            self.client.get("/api/v1/campaigns?limit=101", headers=headers).status_code,
        )

    def test_post_recommendation_override_preserves_system_decision_and_quota(self) -> None:
        registration = self._register_business("campaign-later-override")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )
        campaign_id = created.json()["campaign_id"]

        overridden = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/override",
            headers=headers,
            json={"discount_type": "percentage", "value": 60},
        )

        self.assertEqual(200, overridden.status_code, overridden.text)
        item = overridden.json()
        self.assertTrue(item["owner_override"])
        self.assertEqual(60, float(item["discount_value"]))
        self.assertEqual(
            "system",
            item["decision_details"]["system_recommendation"]["source"],
        )
        self.assertEqual(
            "user_override",
            item["decision_details"]["final_decision"]["source"],
        )
        self.assertTrue(item["decision_details"]["final_decision"]["warnings"])
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(1, usage.json()["campaign_recommendations"]["used"])

    def test_invalid_later_override_keeps_original_campaign(self) -> None:
        registration = self._register_business("campaign-invalid-override")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )
        campaign_id = created.json()["campaign_id"]

        rejected = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/override",
            headers=headers,
            json={"discount_type": "fixed_amount", "value": 500},
        )
        history = self.client.get("/api/v1/campaigns", headers=headers)

        self.assertEqual(422, rejected.status_code, rejected.text)
        self.assertFalse(history.json()[0]["owner_override"])
        self.assertEqual(30, float(history.json()[0]["discount_value"]))

    def test_campaign_publish_provides_link_qr_public_coupon_and_view_count(self) -> None:
        registration = self._register_business("campaign-publish")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()

        published = self.client.post(
            f"/api/v1/campaigns/{created['campaign_id']}/publish", headers=headers
        )
        repeated = self.client.post(
            f"/api/v1/campaigns/{created['campaign_id']}/publish", headers=headers
        )

        self.assertEqual(200, published.status_code, published.text)
        self.assertEqual(200, repeated.status_code, repeated.text)
        body = published.json()
        self.assertEqual("active", body["status"])
        self.assertEqual(body["public_code"], repeated.json()["public_code"])
        self.assertTrue(body["public_link"].endswith(f"/coupon/{body['public_code']}"))
        self.assertIn(body["public_link"], body["texts"]["instagram"])
        self.assertIn(body["public_link"], body["texts"]["whatsapp"])

        public = self.client.get(f"/api/v1/public/coupons/{body['public_code']}")
        qr = self.client.get(f"/api/v1/public/coupons/{body['public_code']}/qr.png")
        viewed = self.client.post(f"/api/v1/public/coupons/{body['public_code']}/view")
        history = self.client.get("/api/v1/campaigns", headers=headers)

        self.assertEqual(200, public.status_code, public.text)
        self.assertEqual("Lego Seti", public.json()["product_name"])
        self.assertTrue(public.json()["is_redeemable"])
        self.assertEqual(200, qr.status_code, qr.text)
        self.assertEqual("image/png", qr.headers["content-type"])
        self.assertTrue(qr.content.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(200, viewed.status_code, viewed.text)
        self.assertEqual(1, history.json()[0]["qr_view_count"])
        with Session(engine) as session:
            publication_logs = session.exec(
                select(ActivityLog).where(
                    ActivityLog.entity_id == UUID(created["campaign_id"]),
                    ActivityLog.action == "campaign.published",
                )
            ).all()
        self.assertEqual(1, len(publication_logs))

    def test_public_coupon_views_are_private_deduplicated_limited_and_qr_cached(self) -> None:
        registration = self._register_business("coupon-view-controls")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        campaign = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        publication = self.client.post(
            f"/api/v1/campaigns/{campaign['campaign_id']}/publish",
            headers=headers,
        ).json()
        view_url = f"/api/v1/public/coupons/{publication['public_code']}/view"

        with patch.object(public_coupon_router, "PUBLIC_COUPON_VIEW_SOURCE_LIMIT", 2):
            first = self.client.post(view_url, headers={"X-Visitor-ID": "visitor-alpha"})
            duplicate = self.client.post(view_url, headers={"X-Visitor-ID": "visitor-alpha"})
            second = self.client.post(view_url, headers={"X-Visitor-ID": "visitor-beta"})
            limited = self.client.post(view_url, headers={"X-Visitor-ID": "visitor-gamma"})

        self.assertTrue(first.json()["counted"])
        self.assertFalse(duplicate.json()["counted"])
        self.assertTrue(second.json()["counted"])
        self.assertEqual(429, limited.status_code, limited.text)
        self.assertGreater(int(limited.headers["Retry-After"]), 0)

        with Session(engine) as session:
            views = session.exec(
                select(PublicCouponView).where(
                    PublicCouponView.campaign_id == UUID(campaign["campaign_id"])
                )
            ).all()
            persisted_campaign = session.get(Campaign, UUID(campaign["campaign_id"]))
        self.assertEqual(2, len(views))
        self.assertEqual(2, persisted_campaign.qr_view_count)
        for view in views:
            self.assertEqual(64, len(view.source_hash))
            self.assertEqual(64, len(view.visitor_hash))
            self.assertNotIn("visitor-", view.visitor_hash)
            self.assertNotIn("testclient", view.source_hash)

        public_coupon_router._render_qr_png.cache_clear()
        qr_url = f"/api/v1/public/coupons/{publication['public_code']}/qr.png"
        first_qr = self.client.get(qr_url)
        second_qr = self.client.get(qr_url)
        cache_info = public_coupon_router._render_qr_png.cache_info()
        self.assertEqual(200, first_qr.status_code)
        self.assertEqual(first_qr.content, second_qr.content)
        self.assertEqual(1, cache_info.misses)
        self.assertEqual(1, cache_info.hits)
        self.assertIn("immutable", second_qr.headers["Cache-Control"])

    def test_concurrent_same_visitor_counts_public_coupon_once(self) -> None:
        registration = self._register_business("coupon-view-race")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        campaign = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        publication = self.client.post(
            f"/api/v1/campaigns/{campaign['campaign_id']}/publish",
            headers=headers,
        ).json()
        url = f"/api/v1/public/coupons/{publication['public_code']}/view"

        def view(_: int):
            return self.client.post(url, headers={"X-Visitor-ID": "same-visitor"})

        with ThreadPoolExecutor(max_workers=8) as executor:
            responses = list(executor.map(view, range(8)))
        self.assertTrue(all(response.status_code == 200 for response in responses))
        self.assertEqual(1, sum(response.json()["counted"] for response in responses))
        with Session(engine) as session:
            persisted = session.get(Campaign, UUID(campaign["campaign_id"]))
            view_count = session.exec(
                select(func.count()).select_from(PublicCouponView).where(
                    PublicCouponView.campaign_id == UUID(campaign["campaign_id"])
                )
            ).one()
        self.assertEqual(1, persisted.qr_view_count)
        self.assertEqual(1, view_count)

    def test_concurrent_rotating_visitors_respect_source_limit(self) -> None:
        registration = self._register_business("coupon-source-limit-race")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        campaign = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        publication = self.client.post(
            f"/api/v1/campaigns/{campaign['campaign_id']}/publish",
            headers=headers,
        ).json()
        url = f"/api/v1/public/coupons/{publication['public_code']}/view"

        def view(index: int):
            return self.client.post(
                url, headers={"X-Visitor-ID": f"rotating-visitor-{index}"}
            )

        with (
            patch.object(public_coupon_router, "PUBLIC_COUPON_VIEW_SOURCE_LIMIT", 3),
            ThreadPoolExecutor(max_workers=10) as executor,
        ):
            responses = list(executor.map(view, range(10)))
        statuses = [response.status_code for response in responses]
        self.assertEqual(3, statuses.count(200))
        self.assertEqual(7, statuses.count(429))
        with Session(engine) as session:
            persisted = session.get(Campaign, UUID(campaign["campaign_id"]))
            view_count = session.exec(
                select(func.count()).select_from(PublicCouponView).where(
                    PublicCouponView.campaign_id == UUID(campaign["campaign_id"])
                )
            ).one()
        self.assertEqual(3, persisted.qr_view_count)
        self.assertEqual(3, view_count)

    def test_free_plan_enforces_one_active_qr_campaign(self) -> None:
        registration = self._register_business("campaign-qr-limit")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        first = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        second = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()

        first_publish = self.client.post(
            f"/api/v1/campaigns/{first['campaign_id']}/publish", headers=headers
        )
        second_publish = self.client.post(
            f"/api/v1/campaigns/{second['campaign_id']}/publish", headers=headers
        )

        self.assertEqual(200, first_publish.status_code, first_publish.text)
        self.assertEqual(403, second_publish.status_code, second_publish.text)
        self.assertIn("aktif QR kampanyası limiti", second_publish.json()["detail"])
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(200, usage.status_code, usage.text)
        self.assertEqual(1, usage.json()["active_qr_campaigns"]["used"])

    def test_redemption_and_manual_performance_can_be_corrected(self) -> None:
        registration = self._register_business("campaign-performance")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        campaign_id = created["campaign_id"]
        self.client.post(f"/api/v1/campaigns/{campaign_id}/publish", headers=headers)

        redeemed = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/redemptions",
            headers={**headers, "Idempotency-Key": "redeem-performance-0001"},
            json={"action": "redeem"},
        )
        reversed_redemption = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/redemptions",
            headers={**headers, "Idempotency-Key": "reverse-performance-0001"},
            json={"action": "reverse"},
        )
        no_more_to_reverse = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/redemptions",
            headers={**headers, "Idempotency-Key": "reverse-performance-0002"},
            json={"action": "reverse"},
        )
        performance = self.client.patch(
            f"/api/v1/campaigns/{campaign_id}/performance",
            headers=headers,
            json={
                "sold_quantity": 7,
                "realized_revenue": 975.10,
                "notes": "Gün sonu kasa kaydı",
            },
        )

        self.assertEqual(1, redeemed.json()["redemption_count"])
        self.assertEqual(0, reversed_redemption.json()["redemption_count"])
        self.assertEqual(409, no_more_to_reverse.status_code, no_more_to_reverse.text)
        self.assertEqual(200, performance.status_code, performance.text)
        self.assertEqual(7, performance.json()["sold_quantity"])
        self.assertEqual(975.1, float(performance.json()["realized_revenue"]))
        self.assertEqual("Gün sonu kasa kaydı", performance.json()["performance_notes"])
        with Session(engine) as session:
            actions = {
                item.action
                for item in session.exec(
                    select(ActivityLog).where(
                        ActivityLog.entity_id == UUID(campaign_id)
                    )
                ).all()
            }
        self.assertIn("campaign.coupon_redeemed", actions)
        self.assertIn("campaign.coupon_redemption_reversed", actions)
        self.assertIn("campaign.performance_updated", actions)

    def test_redemption_idempotency_key_prevents_duplicate_side_effects(self) -> None:
        registration = self._register_business("redemption-idempotency")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        campaign_id = created["campaign_id"]
        self.client.post(f"/api/v1/campaigns/{campaign_id}/publish", headers=headers)
        request_headers = {
            **headers,
            "Idempotency-Key": "cashier-redeem-network-retry-0001",
        }

        def redeem(_: int):
            return self.client.post(
                f"/api/v1/campaigns/{campaign_id}/redemptions",
                headers=request_headers,
                json={"action": "redeem"},
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            first, repeated = executor.map(redeem, (1, 2))
        missing_key = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/redemptions",
            headers=headers,
            json={"action": "redeem"},
        )

        self.assertEqual(1, first.json()["redemption_count"])
        self.assertEqual(1, repeated.json()["redemption_count"])
        self.assertEqual(422, missing_key.status_code)
        with Session(engine) as session:
            request_count = session.exec(
                select(func.count()).select_from(CampaignRedemptionRequest).where(
                    CampaignRedemptionRequest.campaign_id == UUID(campaign_id)
                )
            ).one()
            activity_count = session.exec(
                select(func.count()).select_from(ActivityLog).where(
                    ActivityLog.entity_id == UUID(campaign_id),
                    ActivityLog.action == "campaign.coupon_redeemed",
                )
            ).one()
        self.assertEqual(1, request_count)
        self.assertEqual(1, activity_count)

    def test_unpublished_campaign_rejects_performance_write(self) -> None:
        registration = self._register_business("unpublished-performance")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        response = self.client.patch(
            f"/api/v1/campaigns/{created['campaign_id']}/performance",
            headers=headers,
            json={"sold_quantity": 1, "realized_revenue": 100, "notes": None},
        )
        self.assertEqual(409, response.status_code, response.text)

    def test_main_and_alternative_selection_is_persisted_consistently(self) -> None:
        registration = self._register_business("campaign-selection")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        campaign_id = created["campaign_id"]
        original_system = created["system_recommendation"]
        original_alternatives = created["alternative_recommendations"]
        selected_alternative = original_alternatives[-1]

        alternative = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=headers,
            json={
                "selection": "alternative",
                "alternative_rank": selected_alternative["rank"],
            },
        )
        self.assertEqual(200, alternative.status_code, alternative.text)
        alternative_body = alternative.json()
        details = alternative_body["decision_details"]
        self.assertEqual(original_system, details["system_recommendation"])
        self.assertEqual(original_alternatives, details["alternative_recommendations"])
        self.assertEqual(selected_alternative["decision"], details["final_decision"])
        self.assertEqual(selected_alternative["rank"], details["selected_decision_rank"])
        self.assertEqual(
            float(selected_alternative["decision"]["discount"]["value"]),
            float(alternative_body["discount_value"]),
        )
        self.assertEqual(
            float(selected_alternative["decision"]["discounted_price"]),
            float(alternative_body["discounted_price"]),
        )
        self.assertFalse(alternative_body["owner_override"])

        main = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=headers,
            json={"selection": "main"},
        )
        self.assertEqual(200, main.status_code, main.text)
        self.assertEqual(
            original_system,
            main.json()["decision_details"]["final_decision"],
        )
        self.assertEqual(1, main.json()["decision_details"]["selected_decision_rank"])
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(1, usage.json()["campaign_recommendations"]["used"])

    def test_saved_user_override_can_be_selected_again(self) -> None:
        registration = self._register_business("campaign-override-selection")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        campaign_id = created["campaign_id"]

        overridden = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/override",
            headers=headers,
            json={"discount_type": "percentage", "value": 12},
        )
        self.assertEqual(200, overridden.status_code, overridden.text)
        override_decision = overridden.json()["decision_details"]["final_decision"]

        main = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=headers,
            json={"selection": "main"},
        )
        restored = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=headers,
            json={"selection": "user_override"},
        )

        self.assertEqual(200, main.status_code, main.text)
        self.assertFalse(main.json()["owner_override"])
        self.assertEqual(200, restored.status_code, restored.text)
        restored_body = restored.json()
        self.assertTrue(restored_body["owner_override"])
        self.assertEqual(
            override_decision,
            restored_body["decision_details"]["final_decision"],
        )
        self.assertEqual(
            {
                "selection": "user_override",
                "alternative_rank": None,
            },
            restored_body["decision_details"]["selected_recommendation"],
        )

    def test_campaign_preview_persists_only_free_analysis_audit(self) -> None:
        registration = self._register_business("campaign-preview")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        payload = self._campaign_payload(product["id"])
        payload["ml_prediction"] = None

        response = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=payload
        )

        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual("preview", response.json()["mode"])
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(0, usage.json()["campaign_recommendations"]["used"])
        with Session(engine) as session:
            count = session.exec(
                select(func.count()).select_from(Campaign).where(
                    Campaign.product_id == UUID(product["id"])
                )
            ).one()
            analysis_count = session.exec(
                select(func.count()).select_from(AnalysisRun).where(
                    AnalysisRun.product_id == UUID(product["id"]),
                    AnalysisRun.trigger_source == "campaign",
                )
            ).one()
        self.assertEqual(0, count)
        self.assertEqual(1, analysis_count)

    def test_live_provider_outputs_feed_campaign_without_demo_input(self) -> None:
        registration = self._register_business("campaign-live-analysis")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        demo_payload = self._campaign_payload(product["id"])
        resolution = CampaignAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                demo_payload["image_analysis"]
            ),
            ml_prediction=CampaignMLPredictionInput.model_validate(
                demo_payload["ml_prediction"]
            ),
            sources={
                "image_analysis": "provider",
                "ml_prediction": "provider",
            },
            model_versions={"cv": "heuristic-1.0.0"},
        )
        live_payload = {
            key: value
            for key, value in demo_payload.items()
            if key not in {"image_analysis", "ml_prediction"}
        }
        live_payload["demo_mode"] = False

        with patch.object(
            campaign_router,
            "resolve_campaign_analyses",
            return_value=resolution,
        ) as provider:
            response = self.client.post(
                "/api/v1/campaigns/recommend",
                headers=headers,
                json=live_payload,
            )

        self.assertEqual(200, response.status_code, response.text)
        body = response.json()
        self.assertFalse(body["demo_mode"])
        self.assertEqual("ready", body["mode"])
        self.assertEqual(
            {"image_analysis": "provider", "ml_prediction": "provider"},
            body["analysis_sources"],
        )
        provider.assert_called_once()
        with Session(engine) as session:
            run = session.get(AnalysisRun, UUID(body["analysis_run_id"]))
            self.assertEqual(
                {"cv": "heuristic-1.0.0"},
                run.model_versions,
            )
        usage = self.client.get("/api/v1/account/usage", headers=headers).json()
        self.assertEqual(1, usage["campaign_recommendations"]["used"])
        self.assertEqual(0, usage["image_analyses"]["used"])

    def test_campaign_integration_payload_is_bounded_and_demo_mode_is_marked(self) -> None:
        registration = self._register_business("bounded-campaign-input")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)

        too_many_candidates = self._campaign_payload(product["id"])
        candidate = too_many_candidates["ml_prediction"]["campaign_candidates"][0]
        too_many_candidates["ml_prediction"]["campaign_candidates"] = [
            dict(candidate) for _ in range(21)
        ]
        bounded = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=too_many_candidates,
        )
        self.assertEqual(422, bounded.status_code, bounded.text)

        unknown_nested_field = self._campaign_payload(product["id"])
        unknown_nested_field["image_analysis"]["recursive_blob"] = {"x": "y"}
        rejected_extra = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=unknown_nested_field,
        )
        self.assertEqual(422, rejected_extra.status_code, rejected_extra.text)

        demo_payload = self._campaign_payload(product["id"])
        demo = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=demo_payload
        )
        self.assertEqual(200, demo.status_code, demo.text)
        self.assertTrue(demo.json()["demo_mode"])
        history = self.client.get("/api/v1/campaigns", headers=headers)
        self.assertTrue(history.json()[0]["decision_details"]["demo_mode"])

        with patch.object(campaign_router, "APP_ENVIRONMENT", "production"):
            production = self.client.post(
                "/api/v1/campaigns/recommend", headers=headers, json=demo_payload
            )
        self.assertEqual(422, production.status_code, production.text)

        unlabeled_payload = self._campaign_payload(product["id"])
        unlabeled_payload["demo_mode"] = False
        unlabeled = self.client.post(
            "/api/v1/campaigns/recommend", headers=headers, json=unlabeled_payload
        )
        self.assertEqual(422, unlabeled.status_code, unlabeled.text)

    def test_campaign_analysis_is_free_when_future_image_quota_is_full(self) -> None:
        registration = self._register_business("image-analysis-limit")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        user_id = UUID(registration["account"]["id"])
        with Session(engine) as session:
            session.add(
                UsageEvent(
                    business_id=business_id,
                    actor_user_id=user_id,
                    metric="image_analysis",
                    quantity=3,
                )
            )
            session.commit()

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=self._campaign_payload(product["id"]),
        )

        self.assertEqual(200, response.status_code, response.text)
        with Session(engine) as session:
            campaign_count = session.exec(
                select(func.count()).select_from(Campaign).where(
                    Campaign.business_id == business_id
                )
            ).one()
            campaign_usage = session.exec(
                select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                    UsageEvent.business_id == business_id,
                    UsageEvent.metric == "campaign_recommendation",
                )
            ).one()
        self.assertEqual(1, campaign_count)
        self.assertEqual(1, campaign_usage)

    def test_free_live_campaign_analysis_calls_provider_when_future_quota_is_full(self) -> None:
        registration = self._register_business("live-analysis-limit")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        user_id = UUID(registration["account"]["id"])
        with Session(engine) as session:
            session.add(
                UsageEvent(
                    business_id=business_id,
                    actor_user_id=user_id,
                    metric="image_analysis",
                    quantity=3,
                )
            )
            session.commit()
        live_payload = self._campaign_payload(product["id"])
        live_payload["image_analysis"] = None
        live_payload["ml_prediction"] = None
        live_payload["demo_mode"] = False

        with (
            patch.object(
                campaign_router,
                "live_analysis_will_run",
                return_value=True,
            ),
            patch.object(
                campaign_router,
                "resolve_campaign_analyses",
                return_value=CampaignAnalysisResolution(
                    image_analysis=CampaignImageAnalysisInput.model_validate(
                        self._campaign_payload(product["id"])["image_analysis"]
                    ),
                    ml_prediction=CampaignMLPredictionInput.model_validate(
                        self._campaign_payload(product["id"])["ml_prediction"]
                    ),
                    sources={
                        "image_analysis": "provider",
                        "ml_prediction": "provider",
                    },
                ),
            ) as provider,
        ):
            response = self.client.post(
                "/api/v1/campaigns/recommend",
                headers=self._headers(registration),
                json=live_payload,
            )

        self.assertEqual(200, response.status_code, response.text)
        provider.assert_called_once()

    def test_exhausted_campaign_quota_blocks_provider_before_external_work(self) -> None:
        registration = self._register_business("provider-preflight-limit")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        user_id = UUID(registration["account"]["id"])
        with Session(engine) as session:
            plan = session.get(PlanDefinition, "free")
            session.add(
                UsageEvent(
                    business_id=business_id,
                    actor_user_id=user_id,
                    metric="campaign_recommendation",
                    quantity=plan.monthly_campaign_recommendation_limit,
                )
            )
            session.commit()
        live_payload = self._campaign_payload(product["id"])
        live_payload["image_analysis"] = None
        live_payload["ml_prediction"] = None
        live_payload["demo_mode"] = False

        with (
            patch.object(
                campaign_router,
                "live_analysis_will_run",
                return_value=True,
            ),
            patch.object(campaign_router, "resolve_campaign_analyses") as provider,
        ):
            response = self.client.post(
                "/api/v1/campaigns/recommend",
                headers=self._headers(registration),
                json=live_payload,
            )

        self.assertEqual(403, response.status_code, response.text)
        provider.assert_not_called()

    def test_request_body_limit_rejects_oversized_json_before_validation(self) -> None:
        response = self.client.post(
            "/api/v1/auth/register",
            content=b'{' + b'"padding":"' + (b"x" * 300_000) + b'"}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(413, response.status_code, response.text)

    def test_pending_subscription_can_read_campaign_history(self) -> None:
        registration = self._register_business("pending-history")
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        product = Product(
            business_id=business_id,
            name="Bekleyen Ürün",
            category="Test",
            price=100,
            cost=50,
            stock=1,
        )
        with Session(engine) as session:
            session.add(product)
            session.flush()
            campaign = Campaign(
                business_id=business_id,
                product_id=product.id,
                status="preview",
                goals=[],
                decision_details={"mode": "preview", "demo_mode": True},
            )
            session.add(campaign)
            session.commit()
            campaign_id = campaign.id

        history = self.client.get(
            "/api/v1/campaigns", headers=self._headers(registration)
        )
        self.assertEqual(200, history.status_code, history.text)
        self.assertIn(str(campaign_id), {item["id"] for item in history.json()})

    def test_expired_subscription_period_blocks_plan_protected_actions(self) -> None:
        registration = self._register_business("expired-subscription")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            subscription = session.exec(
                select(BusinessSubscription).where(
                    BusinessSubscription.business_id == business_id
                )
            ).one()
            subscription.period_ends_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            session.add(subscription)
            session.commit()

        recommendation = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        account = self.client.get(
            "/api/v1/account/me",
            headers={"Authorization": f"Bearer {registration['access_token']}"},
        )
        product_create = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Süresi Dolmuş Plan Ürünü",
                "category": "Test",
                "price": 10,
                "cost": 5,
                "stock": 1,
            },
        )
        self.assertEqual(403, recommendation.status_code, recommendation.text)
        self.assertEqual(409, usage.status_code, usage.text)
        self.assertEqual(409, product_create.status_code, product_create.text)
        self.assertEqual("expired", account.json()["workspaces"][0]["subscription_status"])

    def test_campaign_history_computes_ended_status_and_end_is_exclusive(self) -> None:
        registration = self._register_business("campaign-ended-status")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        ).json()
        self.client.post(
            f"/api/v1/campaigns/{created['campaign_id']}/publish", headers=headers
        )
        end = datetime.now(timezone.utc)
        with Session(engine) as session:
            campaign = session.get(Campaign, UUID(created["campaign_id"]))
            details = dict(campaign.decision_details)
            decision = dict(details["final_decision"])
            decision["campaign_end"] = end.isoformat()
            details["final_decision"] = decision
            campaign.decision_details = details
            campaign.status = "active"
            session.add(campaign)
            session.commit()
            session.refresh(campaign)
            self.assertEqual("ended", effective_publication_status(campaign, now=end))

        history = self.client.get("/api/v1/campaigns", headers=headers)
        self.assertEqual("ended", history.json()[0]["status"])

    def test_campaign_endpoint_preserves_manual_override(self) -> None:
        registration = self._register_business("campaign-override")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(
            registration, cost=150, profit_target_percentage=20
        )
        payload = self._campaign_payload(product["id"])
        payload["manual_discount"] = {
            "discount_type": "percentage",
            "value": 20,
        }

        system_only = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json={**payload, "manual_discount": None},
        )

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=payload,
        )

        self.assertEqual(200, system_only.status_code, system_only.text)
        self.assertEqual(200, response.status_code, response.text)
        system_only_body = system_only.json()
        body = response.json()
        self.assertEqual("system", body["system_recommendation"]["source"])
        self.assertEqual("user_override", body["final_decision"]["source"])
        self.assertEqual(
            system_only_body["decision_score"],
            body["main_recommendation_metrics"]["decision_score"],
        )
        self.assertEqual(
            system_only_body["estimated_additional_revenue"],
            body["main_recommendation_metrics"][
                "estimated_additional_revenue"
            ],
        )
        self.assertNotEqual(
            body["decision_score"],
            body["main_recommendation_metrics"]["decision_score"],
        )
        with Session(engine) as session:
            campaign = session.get(Campaign, UUID(body["campaign_id"]))
            self.assertIsNotNone(campaign)
            self.assertTrue(campaign.owner_override)
            stored_main = campaign.decision_details["_selection_catalog"]["main"]
            self.assertEqual(
                body["main_recommendation_metrics"]["decision_score"],
                stored_main["decision_score"],
            )
            self.assertEqual(
                body["main_recommendation_metrics"][
                    "estimated_additional_revenue"
                ],
                stored_main["estimated_additional_revenue"],
            )
        campaign_id = body["campaign_id"]
        main_selected = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=self._headers(registration),
            json={"selection": "main"},
        )
        override_restored = self.client.post(
            f"/api/v1/campaigns/{campaign_id}/selection",
            headers=self._headers(registration),
            json={"selection": "user_override"},
        )
        self.assertEqual(200, main_selected.status_code, main_selected.text)
        self.assertEqual(
            200,
            override_restored.status_code,
            override_restored.text,
        )
        self.assertTrue(override_restored.json()["owner_override"])
        self.assertEqual(
            body["final_decision"],
            override_restored.json()["decision_details"]["final_decision"],
        )

    def test_campaign_limit_is_enforced_before_persistence(self) -> None:
        registration = self._register_business("campaign-limit")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        user_id = UUID(registration["account"]["id"])
        with Session(engine) as session:
            session.add(
                UsageEvent(
                    business_id=business_id,
                    actor_user_id=user_id,
                    metric="campaign_recommendation",
                    quantity=8,
                )
            )
            session.commit()

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(registration),
            json=self._campaign_payload(product["id"]),
        )

        self.assertEqual(403, response.status_code, response.text)
        with Session(engine) as session:
            count = session.exec(
                select(func.count()).select_from(Campaign).where(
                    Campaign.product_id == UUID(product["id"])
                )
            ).one()
            self.assertEqual(0, count)

    def test_concurrent_campaign_requests_respect_workspace_limit(self) -> None:
        registration = self._register_business("campaign-race")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        product = self._create_lego_product(registration)
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        plan_code = f"campaign-one-{uuid4().hex[:8]}"
        with Session(engine) as session:
            session.add(
                PlanDefinition(
                    code=plan_code,
                    name="Tek Kampanya Test Planı",
                    is_premium=False,
                    product_limit=10,
                    monthly_campaign_recommendation_limit=1,
                    monthly_image_analysis_limit=3,
                    active_qr_campaign_limit=1,
                    team_member_limit=2,
                    history_days=30,
                )
            )
            subscription = session.exec(
                select(BusinessSubscription).where(
                    BusinessSubscription.business_id == business_id
                )
            ).one()
            subscription.plan_code = plan_code
            session.add(subscription)
            session.commit()

        headers = self._headers(registration)
        payload = self._campaign_payload(product["id"])

        def recommend() -> int:
            return self.client.post(
                "/api/v1/campaigns/recommend", headers=headers, json=payload
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = sorted(executor.map(lambda _: recommend(), range(2)))

        self.assertEqual([200, 403], statuses)
        with Session(engine) as session:
            usage = session.exec(
                select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                    UsageEvent.business_id == business_id,
                    UsageEvent.metric == "campaign_recommendation",
                )
            ).one()
            campaigns = session.exec(
                select(func.count()).select_from(Campaign).where(
                    Campaign.business_id == business_id
                )
            ).one()
            self.assertEqual(1, usage)
            self.assertEqual(1, campaigns)

    def test_campaign_cannot_use_another_business_product(self) -> None:
        first = self._register_business("campaign-owner")
        self._verify_channel(first, "email")
        self._verify_channel(first, "phone")
        second = self._register_business("campaign-other")
        foreign_product = self._create_lego_product(second)

        response = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=self._headers(first),
            json=self._campaign_payload(foreign_product["id"]),
        )

        self.assertEqual(404, response.status_code, response.text)

    def test_health_and_seeded_plan_limits(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(200, response.status_code)
        readiness = self.client.get("/ready")
        self.assertEqual(200, readiness.status_code)
        self.assertEqual("ready", readiness.json()["status"])
        self.assertEqual(
            {
                "database": "ready",
                "product_image_storage": "ready",
                "analysis_provider_configuration": "ready",
            },
            readiness.json()["components"],
        )

        with Session(engine) as session:
            free_plan = session.get(PlanDefinition, "free")
            premium_plan = session.get(PlanDefinition, "premium")
            self.assertIsNotNone(free_plan)
            self.assertIsNotNone(premium_plan)
            self.assertEqual(8, free_plan.monthly_campaign_recommendation_limit)
            self.assertEqual(3, free_plan.monthly_image_analysis_limit)
            self.assertEqual(2, free_plan.team_member_limit)
            self.assertEqual(10, premium_plan.team_member_limit)

        plans_response = self.client.get("/api/v1/plans")
        self.assertEqual(200, plans_response.status_code)
        free_response = next(
            item for item in plans_response.json() if item["code"] == "free"
        )
        self.assertEqual(8, free_response["monthly_campaign_recommendation_limit"])
        self.assertEqual(3, free_response["monthly_image_analysis_limit"])

    def test_readiness_fails_closed_for_database_and_storage(self) -> None:
        with patch.object(
            backend_main,
            "Session",
            side_effect=SQLAlchemyError("database unavailable"),
        ):
            database_failure = self.client.get("/ready")
        with patch.object(
            backend_main,
            "product_image_storage_ready",
            return_value=False,
        ):
            storage_failure = self.client.get("/ready")
        with patch.object(
            backend_main,
            "analysis_provider_configuration_ready",
            return_value=False,
        ):
            provider_failure = self.client.get("/ready")

        self.assertEqual(503, database_failure.status_code)
        self.assertEqual(503, storage_failure.status_code)
        self.assertEqual(503, provider_failure.status_code)

    def test_workspace_usage_is_shared_and_reports_free_limits(self) -> None:
        registration = self._register_business("usage")
        headers = self._headers(registration)
        initial = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(200, initial.status_code, initial.text)
        self.assertEqual({"used": 0, "limit": 8}, initial.json()["campaign_recommendations"])
        self.assertEqual({"used": 0, "limit": 3}, initial.json()["image_analyses"])
        self.assertEqual({"used": 1, "limit": 2}, initial.json()["team_members"])
        self.assertEqual("pending_verification", initial.json()["subscription_status"])
        self.assertFalse(initial.json()["ai_features_enabled"])

        created = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Limit Sayacı Ürünü",
                "category": "Test",
                "price": 50,
                "cost": 25,
                "stock": 1,
            },
        )
        self.assertEqual(201, created.status_code)
        updated = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual({"used": 1, "limit": 10}, updated.json()["products"])

    def test_individual_registration_creates_no_empty_business(self) -> None:
        with Session(engine) as session:
            before = session.exec(select(func.count()).select_from(Business)).one()

        response = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self._unique_email("individual"),
                "password": "StrongPass123!",
                "display_name": "Bireysel Kullanıcı",
                "registration_type": "individual",
                "business_name": None,
            },
        )

        self.assertEqual(201, response.status_code, response.text)
        self.assertEqual([], response.json()["account"]["workspaces"])
        with Session(engine) as session:
            after = session.exec(select(func.count()).select_from(Business)).one()
        self.assertEqual(before, after)

        products_response = self.client.get(
            "/api/v1/products",
            headers={
                "Authorization": f"Bearer {response.json()['access_token']}"
            },
        )
        self.assertEqual(403, products_response.status_code)

    def test_business_registration_creates_admin_and_free_subscription(self) -> None:
        registration = self._register_business("new-business")
        account = registration["account"]
        self.assertEqual(1, len(account["workspaces"]))
        workspace = account["workspaces"][0]
        workspace_id = UUID(workspace["id"])
        self.assertEqual("admin", workspace["role"])
        self.assertEqual("free", workspace["plan_code"])
        self.assertEqual("pending_verification", workspace["subscription_status"])

        with Session(engine) as session:
            membership = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == workspace_id
                )
            ).one()
            subscription = session.exec(
                select(BusinessSubscription).where(
                    BusinessSubscription.business_id == workspace_id
                )
            ).one()
            self.assertEqual("admin", membership.role)
            self.assertEqual("free", subscription.plan_code)
            self.assertEqual("pending_verification", subscription.status)

    def test_email_and_phone_verification_activate_one_free_trial(self) -> None:
        registration = self._register_business("verified")
        headers = self._headers(registration)

        email_status = self._verify_channel(registration, "email")
        self.assertTrue(email_status["email_verified"])
        self.assertFalse(email_status["phone_verified"])
        self.assertFalse(email_status["free_plan_activated"])

        before_phone = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual("pending_verification", before_phone.json()["subscription_status"])
        self.assertFalse(before_phone.json()["ai_features_enabled"])

        phone_status = self._verify_channel(registration, "phone")
        self.assertTrue(phone_status["email_verified"])
        self.assertTrue(phone_status["phone_verified"])
        self.assertTrue(phone_status["free_plan_activated"])

        after_phone = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual("active", after_phone.json()["subscription_status"])
        self.assertTrue(after_phone.json()["ai_features_enabled"])
        with Session(engine) as session:
            claim_count = session.exec(
                select(func.count()).select_from(FreeTrialClaim)
            ).one()
        self.assertGreaterEqual(claim_count, 1)

    def test_same_phone_cannot_register_for_another_free_business(self) -> None:
        phone = self._unique_phone()
        first = self._register_business("phone-owner", phone)
        self._verify_channel(first, "email")
        self._verify_channel(first, "phone")
        duplicate = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self._unique_email("phone-duplicate"),
                "password": "StrongPass123!",
                "display_name": "İkinci İşletme Sahibi",
                "registration_type": "business",
                "business_name": "İkinci İşletme",
                "business_sector": "Perakende",
                "business_city": "Ankara",
                "phone_number": phone,
            },
        )
        self.assertTrue(first["access_token"])
        self.assertEqual(409, duplicate.status_code)

    def test_verification_requests_are_rate_limited(self) -> None:
        registration = self._register_individual("rate-limit")
        headers = {"Authorization": f"Bearer {registration['access_token']}"}
        responses = [
            self.client.post(
                "/api/v1/auth/verification/email/request", headers=headers
            )
            for _ in range(4)
        ]
        self.assertEqual([200, 200, 200, 429], [item.status_code for item in responses])

    def test_login_and_duplicate_email_handling(self) -> None:
        email = self._unique_email("login")
        payload = {
            "email": email,
            "password": "StrongPass123!",
            "display_name": "Giriş Testi",
            "registration_type": "individual",
            "business_name": None,
        }
        first = self.client.post("/api/v1/auth/register", json=payload)
        duplicate = self.client.post("/api/v1/auth/register", json=payload)
        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": email.upper(), "password": "StrongPass123!"},
        )
        wrong_password = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong"},
        )

        self.assertEqual(201, first.status_code)
        self.assertEqual(409, duplicate.status_code)
        self.assertEqual(200, login.status_code)
        self.assertTrue(login.json()["access_token"])
        self.assertEqual(401, wrong_password.status_code)

    def test_disposable_email_is_rejected(self) -> None:
        response = self.client.post(
            "/api/v1/auth/register",
            headers={"X-Device-ID": uuid4().hex},
            json={
                "email": f"temporary-{uuid4().hex[:8]}@mailinator.com",
                "password": "StrongPass123!",
                "display_name": "Geçici E-posta",
                "registration_type": "individual",
            },
        )
        self.assertEqual(422, response.status_code, response.text)
        self.assertIn("Geçici e-posta", response.json()["detail"])

    def test_device_registration_hard_limit(self) -> None:
        original_limit = abuse_service.REGISTRATION_DEVICE_HARD_LIMIT
        original_ip_limit = abuse_service.REGISTRATION_IP_HARD_LIMIT
        abuse_service.REGISTRATION_DEVICE_HARD_LIMIT = 1
        abuse_service.REGISTRATION_IP_HARD_LIMIT = 1000
        device_id = "rate-test-" + uuid4().hex
        try:
            first = self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email("device-first"),
                    "password": "StrongPass123!",
                    "display_name": "İlk Hesap",
                    "registration_type": "individual",
                },
            )
            second = self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email("device-second"),
                    "password": "StrongPass123!",
                    "display_name": "İkinci Hesap",
                    "registration_type": "individual",
                },
            )
        finally:
            abuse_service.REGISTRATION_DEVICE_HARD_LIMIT = original_limit
            abuse_service.REGISTRATION_IP_HARD_LIMIT = original_ip_limit

        self.assertEqual(201, first.status_code, first.text)
        self.assertEqual(429, second.status_code, second.text)
        with Session(engine) as session:
            attempts = session.exec(
                select(RegistrationAttempt).where(
                    RegistrationAttempt.outcome == "rate_limited"
                )
            ).all()
        self.assertTrue(attempts)

    def test_authenticated_product_crud_flow(self) -> None:
        registration = self._register_business("crud")
        headers = self._headers(registration)
        create_response = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Lego Seti",
                "category": "Oyuncak / Yapı Seti",
                "price": "199.00",
                "cost": "90.00",
                "stock": 48,
            },
        )
        self.assertEqual(201, create_response.status_code, create_response.text)
        product = create_response.json()

        list_response = self.client.get("/api/v1/products", headers=headers)
        update_response = self.client.patch(
            f"/api/v1/products/{product['id']}",
            headers=headers,
            json={"stock": 40},
        )
        delete_response = self.client.delete(
            f"/api/v1/products/{product['id']}", headers=headers
        )

        self.assertEqual(200, list_response.status_code)
        self.assertTrue(any(item["id"] == product["id"] for item in list_response.json()))
        self.assertEqual(40, update_response.json()["stock"])
        self.assertEqual(204, delete_response.status_code)

    def test_product_images_are_versioned_and_third_change_is_marked(self) -> None:
        registration = self._register_business("image-versions")
        self._verify_channel(registration, "email")
        self._verify_channel(registration, "phone")
        headers = self._headers(registration)
        created = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Sürümlü Ürün",
                "category": "Test",
                "price": 100,
                "cost": 50,
                "stock": 10,
                "image_url": "https://images.example.test/v1.jpg",
            },
        )
        self.assertEqual(201, created.status_code, created.text)
        product_id = created.json()["id"]
        for version in (2, 3, 4):
            changed = self.client.patch(
                f"/api/v1/products/{product_id}",
                headers=headers,
                json={
                    "image_url": f"https://images.example.test/v{version}.jpg"
                },
            )
            self.assertEqual(200, changed.status_code, changed.text)

        unchanged = self.client.patch(
            f"/api/v1/products/{product_id}",
            headers=headers,
            json={"image_url": "https://images.example.test/v4.jpg"},
        )
        self.assertEqual(200, unchanged.status_code, unchanged.text)
        versions = self.client.get(
            f"/api/v1/products/{product_id}/images", headers=headers
        )
        self.assertEqual(200, versions.status_code, versions.text)
        self.assertEqual([4, 3, 2, 1], [item["version_number"] for item in versions.json()])
        self.assertEqual([3, 2, 1, 0], [item["change_number"] for item in versions.json()])
        self.assertEqual([True, False, False, False], [item["credit_due"] for item in versions.json()])
        self.assertTrue(versions.json()[0]["is_current"])

        analysis = self.client.post(
            f"/api/v1/products/{product_id}/analysis",
            headers=headers,
            json={"analysis_mode": "detailed"},
        )
        self.assertEqual(200, analysis.status_code, analysis.text)
        self.assertEqual("detailed", analysis.json()["analysis_mode"])
        self.assertEqual("disabled", analysis.json()["source"])
        self.assertEqual(0, analysis.json()["charged_quantity"])
        self.assertTrue(analysis.json()["credit_due"])
        with Session(engine) as session:
            image_rows = session.exec(
                select(ProductImageVersion).where(
                    ProductImageVersion.product_id == UUID(product_id)
                )
            ).all()
            ledger = session.exec(
                select(AnalysisUsageLedger).where(
                    AnalysisUsageLedger.analysis_run_id
                    == UUID(analysis.json()["analysis_run_id"])
                )
            ).one()
        self.assertEqual(4, len(image_rows))
        self.assertEqual("third_change_deferred_v1", ledger.policy_code)

        demo_scores = CampaignImageAnalysisInput.model_validate(
            self._campaign_payload(product_id)["image_analysis"]
        )
        with Session(engine) as session:
            demo_run = AnalysisRun(
                business_id=UUID(
                    registration["account"]["workspaces"][0]["id"]
                ),
                product_id=UUID(product_id),
                product_image_version_id=UUID(versions.json()[0]["id"]),
                requested_by_user_id=UUID(registration["account"]["id"]),
                trigger_source="product",
                analysis_mode="fast",
                status="completed",
                input_snapshot={},
                image_analysis=demo_scores.model_dump(mode="json"),
                analysis_sources={"image_analysis": "demo"},
                model_versions={},
                provider_latency_ms=0,
                completed_at=datetime.now(timezone.utc),
            )
            session.add(demo_run)
            session.commit()
            self.assertIsNone(
                analysis_lifecycle.latest_cached_image_analysis(
                    session,
                    business_id=demo_run.business_id,
                    product_id=demo_run.product_id,
                    image_version_id=demo_run.product_image_version_id,
                    requested_analysis_mode="fast",
                )
            )
            session.delete(demo_run)
            session.commit()

        provider_result = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product_id)["image_analysis"]
            ),
            source="provider",
            model_versions={"cv": "test-heuristic-1"},
        )
        with (
            patch.object(
                analysis_lifecycle,
                "IMAGE_ANALYSIS_QUOTA_ENFORCED",
                True,
            ),
            patch.object(
                product_router,
                "live_product_analysis_will_run",
                return_value=True,
            ),
            patch.object(
                product_router,
                "resolve_product_image_analysis",
                return_value=provider_result,
            ),
        ):
            charged = self.client.post(
                f"/api/v1/products/{product_id}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
            repeated = self.client.post(
                f"/api/v1/products/{product_id}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(200, charged.status_code, charged.text)
        self.assertEqual(1, charged.json()["charged_quantity"])
        self.assertEqual(200, repeated.status_code, repeated.text)
        self.assertEqual(0, repeated.json()["charged_quantity"])

        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            return_value=ProductImageAnalysisResolution(
                image_analysis=None,
                source="provider_failed",
                warnings=("Analiz servisine ulaşılamadı.",),
            ),
        ):
            cached = self.client.post(
                f"/api/v1/products/{product_id}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(200, cached.status_code, cached.text)
        self.assertEqual("cached", cached.json()["source"])
        self.assertIsNotNone(cached.json()["image_analysis"])
        self.assertEqual(0, cached.json()["charged_quantity"])
        with Session(engine) as session:
            cached_run = session.get(
                AnalysisRun,
                UUID(cached.json()["analysis_run_id"]),
            )
            self.assertEqual(
                {"cv": "test-heuristic-1"},
                cached_run.model_versions,
            )
            self.assertEqual(
                repeated.json()["analysis_run_id"],
                cached_run.input_snapshot["_analysis_provenance"][
                    "cached_from_analysis_run_id"
                ],
            )

        history = self.client.get(
            f"/api/v1/products/{product_id}/analyses?limit=2&offset=0",
            headers=headers,
        )
        older_history = self.client.get(
            f"/api/v1/products/{product_id}/analyses?limit=2&offset=2",
            headers=headers,
        )
        self.assertEqual(200, history.status_code, history.text)
        self.assertEqual(2, len(history.json()))
        self.assertEqual(cached.json()["analysis_run_id"], history.json()[0]["analysis_run_id"])
        self.assertEqual("cached", history.json()[0]["source"])
        self.assertIsNotNone(history.json()[0]["image_analysis"])
        self.assertEqual(200, older_history.status_code, older_history.text)
        self.assertEqual(2, len(older_history.json()))
        self.assertNotEqual(
            history.json()[0]["analysis_run_id"],
            older_history.json()[0]["analysis_run_id"],
        )
        invalid_page = self.client.get(
            f"/api/v1/products/{product_id}/analyses?limit=51",
            headers=headers,
        )
        self.assertEqual(422, invalid_page.status_code, invalid_page.text)

        outsider = self._register_business("analysis-history-outsider")
        hidden = self.client.get(
            f"/api/v1/products/{product_id}/analyses",
            headers=self._headers(outsider),
        )
        self.assertEqual(404, hidden.status_code, hidden.text)

        detailed_warnings = (
            "Görüntü servisi geçici olarak yanıt vermedi.",
            "Ayrıntılı sonuç önbellekten de karşılanamadı.",
        )
        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            return_value=ProductImageAnalysisResolution(
                image_analysis=None,
                source="provider_failed",
                warnings=detailed_warnings,
            ),
        ):
            detailed_failure = self.client.post(
                f"/api/v1/products/{product_id}/analysis",
                headers=headers,
                json={"analysis_mode": "detailed"},
            )
        self.assertEqual(200, detailed_failure.status_code, detailed_failure.text)
        self.assertEqual("provider_failed", detailed_failure.json()["source"])
        self.assertIsNone(detailed_failure.json()["image_analysis"])
        self.assertEqual(list(detailed_warnings), detailed_failure.json()["warnings"])

        latest_history = self.client.get(
            f"/api/v1/products/{product_id}/analyses?limit=1",
            headers=headers,
        )
        self.assertEqual(200, latest_history.status_code, latest_history.text)
        self.assertEqual(
            detailed_failure.json()["analysis_run_id"],
            latest_history.json()[0]["analysis_run_id"],
        )
        self.assertEqual(list(detailed_warnings), latest_history.json()[0]["warnings"])

    def test_secure_image_upload_delivery_signature_and_cleanup(self) -> None:
        owner = self._register_business("secure-image-upload")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        jpeg_output = BytesIO()
        source_image = Image.new("RGB", (96, 72), (20, 120, 220))
        source_exif = source_image.getexif()
        source_exif[0x010E] = "should-not-survive-normalization"
        source_image.save(jpeg_output, format="JPEG", exif=source_exif)
        jpeg = jpeg_output.getvalue()

        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("ürün-fotoğrafı.jpg", jpeg, "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        body = uploaded.json()
        self.assertEqual("upload", body["source_type"])
        self.assertEqual(1, body["version_number"])
        self.assertEqual("image/jpeg", body["content_type"])
        self.assertEqual(96, body["width_pixels"])
        self.assertEqual(72, body["height_pixels"])
        self.assertNotIn("content_sha256", body)
        self.assertNotIn("storage_locator", body)

        content = self.client.get(
            f"/api/v1/products/{product['id']}/image-content",
            headers=headers,
        )
        self.assertEqual(200, content.status_code, content.text)
        self.assertEqual("image/jpeg", content.headers["content-type"])
        self.assertEqual("nosniff", content.headers["x-content-type-options"])
        with Image.open(BytesIO(content.content)) as decoded:
            self.assertEqual((96, 72), decoded.size)
            self.assertFalse(decoded.getexif())

        duplicate = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("again.jpg", jpeg, "image/jpeg")},
        )
        self.assertEqual(200, duplicate.status_code, duplicate.text)
        self.assertEqual(body["id"], duplicate.json()["id"])

        with Session(engine) as session:
            version = session.get(ProductImageVersion, UUID(body["id"]))
            self.assertIsNotNone(version)
            self.assertEqual(64, len(version.content_sha256 or ""))
            stored_path = stored_image_path(version.storage_locator)
            signed_url = provider_image_url(version)
        signed_parts = urlsplit(signed_url)
        provider_content = self.client.get(
            signed_parts.path + "?" + signed_parts.query
        )
        self.assertEqual(200, provider_content.status_code, provider_content.text)
        tampered = self.client.get(
            signed_parts.path
            + "?"
            + signed_parts.query[:-1]
            + ("0" if signed_parts.query[-1] != "0" else "1")
        )
        self.assertEqual(404, tampered.status_code, tampered.text)
        expires = int(
            signed_parts.query.split("expires=", 1)[1].split("&", 1)[0]
        )
        with patch.object(image_storage.time, "time", return_value=expires + 1):
            expired = self.client.get(
                signed_parts.path + "?" + signed_parts.query
            )
        self.assertEqual(404, expired.status_code, expired.text)

        outsider = self._register_business("image-outsider")
        forbidden = self.client.get(
            f"/api/v1/products/{product['id']}/image-content",
            headers=self._headers(outsider),
        )
        self.assertEqual(404, forbidden.status_code, forbidden.text)

        deleted = self.client.delete(
            f"/api/v1/products/{product['id']}", headers=headers
        )
        self.assertEqual(204, deleted.status_code, deleted.text)
        self.assertFalse(stored_path.exists())
        gone = self.client.get(signed_parts.path + "?" + signed_parts.query)
        self.assertEqual(404, gone.status_code, gone.text)

    def test_image_upload_rejects_invalid_type_and_oversized_body(self) -> None:
        owner = self._register_business("invalid-image-upload")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        invalid = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("fake.jpg", b"not-an-image", "image/jpeg")},
        )
        unsupported = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("file.pdf", b"%PDF-1.7", "application/pdf")},
        )
        mismatched = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={
                "image": (
                    "wrong.jpg",
                    self._image_bytes("PNG"),
                    "image/jpeg",
                )
            },
        )
        tiny_output = BytesIO()
        Image.new("RGB", (63, 64), (20, 120, 220)).save(
            tiny_output,
            format="PNG",
        )
        too_small = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("tiny.png", tiny_output.getvalue(), "image/png")},
        )
        wide_output = BytesIO()
        Image.new("RGB", (704, 64), (20, 120, 220)).save(
            wide_output,
            format="PNG",
        )
        extreme_aspect = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("wide.png", wide_output.getvalue(), "image/png")},
        )
        oversized = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={
                "image": (
                    "huge.jpg",
                    b"x" * (9 * 1024 * 1024 + 1),
                    "image/jpeg",
                )
            },
        )
        self.assertEqual(422, invalid.status_code, invalid.text)
        self.assertEqual(422, unsupported.status_code, unsupported.text)
        self.assertEqual(422, mismatched.status_code, mismatched.text)
        self.assertEqual(422, too_small.status_code, too_small.text)
        self.assertIn("64×64", too_small.text)
        self.assertEqual(422, extreme_aspect.status_code, extreme_aspect.text)
        self.assertIn("en-boy", extreme_aspect.text)
        self.assertEqual(413, oversized.status_code, oversized.text)

    def test_product_delete_commits_and_queues_file_cleanup_failure(self) -> None:
        owner = self._register_business("cleanup-outbox")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("product.jpg", self._image_bytes(), "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        with Session(engine) as session:
            version = session.get(ProductImageVersion, UUID(uploaded.json()["id"]))
            path = stored_image_path(version.storage_locator)

        with patch.object(
            file_cleanup_service,
            "delete_stored_image",
            side_effect=PermissionError("locked"),
        ):
            deleted = self.client.delete(
                f"/api/v1/products/{product['id']}", headers=headers
            )

        self.assertEqual(204, deleted.status_code, deleted.text)
        self.assertTrue(path.exists())
        missing_product = self.client.get(
            f"/api/v1/products/{product['id']}", headers=headers
        )
        self.assertEqual(404, missing_product.status_code, missing_product.text)
        with Session(engine) as session:
            task = session.exec(
                select(FileCleanupTask).where(
                    FileCleanupTask.storage_locator == version.storage_locator
                )
            ).one()
            self.assertEqual("pending", task.status)
            self.assertEqual(1, task.attempts)
            file_cleanup_service.process_file_cleanup_tasks(session, [task.id])
            session.refresh(task)
            self.assertEqual("completed", task.status)
            self.assertEqual(2, task.attempts)
        self.assertFalse(path.exists())

    def test_image_upload_reports_dimensions_after_exif_orientation(self) -> None:
        owner = self._register_business("oriented-image-upload")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        output = BytesIO()
        source = Image.new("RGB", (96, 72), (90, 40, 180))
        exif = source.getexif()
        exif[274] = 6
        source.save(output, format="JPEG", exif=exif)

        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=self._headers(owner),
            files={"image": ("oriented.jpg", output.getvalue(), "image/jpeg")},
        )

        self.assertEqual(200, uploaded.status_code, uploaded.text)
        self.assertEqual(72, uploaded.json()["width_pixels"])
        self.assertEqual(96, uploaded.json()["height_pixels"])
        content = self.client.get(
            f"/api/v1/products/{product['id']}/image-content",
            headers=self._headers(owner),
        )
        with Image.open(BytesIO(content.content)) as normalized:
            self.assertEqual((72, 96), normalized.size)
            self.assertFalse(normalized.getexif())

    def test_image_upload_requires_verified_ai_access(self) -> None:
        owner = self._register_business("unverified-image-upload")
        product = self._create_lego_product(owner)

        denied = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=self._headers(owner),
            files={
                "image": ("product.jpg", self._image_bytes(), "image/jpeg")
            },
        )

        self.assertEqual(403, denied.status_code, denied.text)
        with Session(engine) as session:
            count = session.exec(
                select(func.count()).select_from(ProductImageVersion).where(
                    ProductImageVersion.product_id == UUID(product["id"])
                )
            ).one()
        self.assertEqual(0, count)

    def test_image_upload_enforces_storage_version_and_rate_quotas(self) -> None:
        owner = self._register_business("image-upload-quotas")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        first_bytes = self._image_bytes(color=(10, 20, 30))
        second_bytes = self._image_bytes(color=(200, 100, 50))

        with Session(engine) as session:
            plan = session.get(PlanDefinition, "free")
            self.assertIsNotNone(plan)
            original_limits = (
                plan.product_image_storage_limit_bytes,
                plan.product_image_version_limit,
                plan.hourly_product_image_upload_limit,
            )
            plan.product_image_version_limit = 1
            session.add(plan)
            session.commit()

        try:
            first = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={"image": ("first.jpg", first_bytes, "image/jpeg")},
            )
            self.assertEqual(200, first.status_code, first.text)

            version_denied = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={"image": ("second.jpg", second_bytes, "image/jpeg")},
            )
            self.assertEqual(403, version_denied.status_code, version_denied.text)
            self.assertIn("görsel sürümü", version_denied.text)

            with Session(engine) as session:
                plan = session.get(PlanDefinition, "free")
                plan.product_image_version_limit = original_limits[1]
                plan.product_image_storage_limit_bytes = first.json()["file_size_bytes"] + 1
                session.add(plan)
                session.commit()

            storage_denied = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={"image": ("second.jpg", second_bytes, "image/jpeg")},
            )
            self.assertEqual(403, storage_denied.status_code, storage_denied.text)
            self.assertIn("depolama sınırı", storage_denied.text)

            with Session(engine) as session:
                plan = session.get(PlanDefinition, "free")
                plan.product_image_storage_limit_bytes = original_limits[0]
                plan.hourly_product_image_upload_limit = 1
                session.add(plan)
                session.commit()

            rate_denied = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={"image": ("second.jpg", second_bytes, "image/jpeg")},
            )
            self.assertEqual(429, rate_denied.status_code, rate_denied.text)
            self.assertIn("Saatlik", rate_denied.text)

            with Session(engine) as session:
                versions = session.exec(
                    select(ProductImageVersion).where(
                        ProductImageVersion.product_id == UUID(product["id"])
                    )
                ).all()
            self.assertEqual(1, len(versions))
        finally:
            with Session(engine) as session:
                plan = session.get(PlanDefinition, "free")
                (
                    plan.product_image_storage_limit_bytes,
                    plan.product_image_version_limit,
                    plan.hourly_product_image_upload_limit,
                ) = original_limits
                session.add(plan)
                session.commit()

    def test_image_history_prune_keeps_versions_referenced_by_analysis(self) -> None:
        owner = self._register_business("image-history-prune")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)

        uploads = []
        for index, color in enumerate(
            ((220, 20, 20), (20, 220, 20), (20, 20, 220)),
            start=1,
        ):
            uploaded = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={
                    "image": (
                        f"version-{index}.jpg",
                        self._image_bytes(color=color),
                        "image/jpeg",
                    )
                },
            )
            self.assertEqual(200, uploaded.status_code, uploaded.text)
            uploads.append(uploaded.json())
            if index == 2:
                analyzed = self.client.post(
                    f"/api/v1/products/{product['id']}/analysis",
                    headers=headers,
                    json={"analysis_mode": "fast", "demo_mode": True},
                )
                self.assertEqual(200, analyzed.status_code, analyzed.text)

        with Session(engine) as session:
            first_version = session.get(
                ProductImageVersion,
                UUID(uploads[0]["id"]),
            )
            first_path = stored_image_path(first_version.storage_locator)

        pruned = self.client.post(
            f"/api/v1/products/{product['id']}/images/prune",
            headers=headers,
        )

        self.assertEqual(200, pruned.status_code, pruned.text)
        self.assertEqual(1, pruned.json()["deleted_versions"])
        self.assertEqual(1, pruned.json()["retained_referenced_versions"])
        self.assertEqual(
            uploads[0]["file_size_bytes"],
            pruned.json()["scheduled_reclaim_bytes"],
        )
        self.assertFalse(first_path.exists())
        remaining = self.client.get(
            f"/api/v1/products/{product['id']}/images",
            headers=headers,
        )
        self.assertEqual(
            [3, 2],
            [item["version_number"] for item in remaining.json()],
        )

    def test_image_content_version_query_returns_the_requested_immutable_file(self) -> None:
        owner = self._register_business("immutable-image-content")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        first_bytes = self._image_bytes(color=(250, 20, 20))
        second_bytes = self._image_bytes(color=(20, 20, 250))

        first = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("first.jpg", first_bytes, "image/jpeg")},
        )
        second = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("second.jpg", second_bytes, "image/jpeg")},
        )
        self.assertEqual(200, first.status_code, first.text)
        self.assertEqual(200, second.status_code, second.text)

        historical = self.client.get(
            f"/api/v1/products/{product['id']}/image-content?v={first.json()['id']}",
            headers=headers,
        )
        current = self.client.get(
            f"/api/v1/products/{product['id']}/image-content?v={second.json()['id']}",
            headers=headers,
        )
        self.assertEqual(200, historical.status_code, historical.text)
        self.assertEqual(200, current.status_code, current.text)
        self.assertNotEqual(historical.content, current.content)
        with Image.open(BytesIO(historical.content)) as historical_image:
            self.assertGreater(historical_image.getpixel((20, 20))[0], 200)
        with Image.open(BytesIO(current.content)) as current_image:
            self.assertGreater(current_image.getpixel((20, 20))[2], 200)

    def test_product_image_preview_returns_scores_without_using_quota(self) -> None:
        owner = self._register_business("product-analysis-preview")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        created = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Ön İzleme Ürünü",
                "category": "Test",
                "price": 120,
                "cost": 70,
                "stock": 12,
                "image_url": "https://images.example.test/preview.jpg",
            },
        )
        self.assertEqual(201, created.status_code, created.text)
        product_id = created.json()["id"]

        preview = self.client.post(
            f"/api/v1/products/{product_id}/analysis",
            headers=headers,
            json={"analysis_mode": "fast", "demo_mode": True},
        )

        self.assertEqual(200, preview.status_code, preview.text)
        body = preview.json()
        self.assertEqual("preview", body["source"])
        self.assertEqual(78, body["image_analysis"]["photo_quality_score"])
        self.assertEqual(0, body["charged_quantity"])
        self.assertFalse(body["credit_due"])
        self.assertIn("ön izleme verisiyle", body["warnings"][0])
        usage = self.client.get("/api/v1/account/usage", headers=headers)
        self.assertEqual(200, usage.status_code, usage.text)
        self.assertEqual(0, usage.json()["image_analyses"]["used"])

        history = self.client.get(
            f"/api/v1/products/{product_id}/analyses",
            headers=headers,
        )
        self.assertEqual(200, history.status_code, history.text)
        self.assertEqual("preview", history.json()[0]["source"])

        with patch.object(product_router, "APP_ENVIRONMENT", "production"):
            production = self.client.post(
                f"/api/v1/products/{product_id}/analysis",
                headers=headers,
                json={"analysis_mode": "fast", "demo_mode": True},
            )
        self.assertEqual(422, production.status_code, production.text)

    def test_uploaded_image_analysis_uses_short_lived_provider_url(self) -> None:
        owner = self._register_business("uploaded-analysis-url")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={
                "image": ("product.png", self._image_bytes("PNG"), "image/png")
            },
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        resolution = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product["id"])["image_analysis"]
            ),
            source="provider",
        )
        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            return_value=resolution,
        ) as provider:
            analyzed = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(200, analyzed.status_code, analyzed.text)
        provider_url = provider.call_args.args[2]
        self.assertIn("/api/v1/provider-images/", provider_url)
        self.assertIn("signature=", provider_url)
        self.assertNotIn("/image-content", provider_url)

    def test_product_analysis_idempotency_replays_without_second_provider_call(self) -> None:
        owner = self._register_business("analysis-idempotency")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = {
            **self._headers(owner),
            "Idempotency-Key": "product-analysis-retry-0001",
        }
        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("product.jpg", self._image_bytes(), "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        provider_result = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product["id"])["image_analysis"]
            ),
            source="provider",
        )

        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            return_value=provider_result,
        ) as provider:
            first = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
            replay = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
            conflict = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "detailed"},
            )
            changed_image = self.client.post(
                f"/api/v1/products/{product['id']}/image",
                headers=headers,
                files={
                    "image": (
                        "changed.jpg",
                        self._image_bytes(color=(180, 40, 40)),
                        "image/jpeg",
                    )
                },
            )
            stale_snapshot = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )

        self.assertEqual(200, first.status_code, first.text)
        self.assertEqual(200, replay.status_code, replay.text)
        self.assertEqual(first.json(), replay.json())
        self.assertEqual(1, provider.call_count)
        self.assertEqual(409, conflict.status_code, conflict.text)
        self.assertEqual(200, changed_image.status_code, changed_image.text)
        self.assertEqual(409, stale_snapshot.status_code, stale_snapshot.text)

    def test_stale_product_analysis_is_audited_with_original_metadata(self) -> None:
        owner = self._register_business("stale-product-analysis")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("product.jpg", self._image_bytes(), "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        provider_result = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product["id"])["image_analysis"]
            ),
            source="provider",
            provider_latency_ms=321,
        )

        def mutate_product(*_args) -> ProductImageAnalysisResolution:
            with Session(engine) as mutation_session:
                stored = mutation_session.get(Product, UUID(product["id"]))
                stored.name = "Analiz Sırasında Değişen Ad"
                mutation_session.add(stored)
                mutation_session.commit()
            return provider_result

        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            side_effect=mutate_product,
        ):
            response = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )

        self.assertEqual(409, response.status_code, response.text)
        with Session(engine) as session:
            run = session.exec(
                select(AnalysisRun)
                .where(
                    AnalysisRun.product_id == UUID(product["id"]),
                    AnalysisRun.trigger_source == "product",
                )
                .order_by(AnalysisRun.created_at.desc())
            ).first()
            ledger = session.exec(
                select(AnalysisUsageLedger).where(
                    AnalysisUsageLedger.analysis_run_id == run.id
                )
            ).one()
        self.assertEqual("stale_input_discarded", run.error_code)
        self.assertEqual("Lego Seti", run.input_snapshot["product"]["name"])
        self.assertEqual("Oyuncak / Yapı Seti", run.input_snapshot["product"]["category"])
        self.assertEqual("1.0", run.input_snapshot["contract_version"])
        self.assertEqual(321, run.provider_latency_ms)
        self.assertEqual(0, ledger.charged_quantity)

    def test_stale_campaign_provider_call_is_audited_and_reservation_released(self) -> None:
        owner = self._register_business("stale-campaign-analysis")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        provider_result = CampaignAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product["id"])["image_analysis"]
            ),
            ml_prediction=CampaignMLPredictionInput.model_validate(
                self._campaign_payload(product["id"])["ml_prediction"]
            ),
            sources={"image_analysis": "provider", "ml_prediction": "provider"},
            provider_latency_ms=654,
        )
        payload = self._campaign_payload(product["id"])
        payload["image_analysis"] = None
        payload["ml_prediction"] = None
        payload["demo_mode"] = False

        def mutate_product(*_args) -> CampaignAnalysisResolution:
            with Session(engine) as mutation_session:
                stored = mutation_session.get(Product, UUID(product["id"]))
                stored.category = "Analiz Sırasında Değişen Kategori"
                mutation_session.add(stored)
                mutation_session.commit()
            return provider_result

        with (
            patch.object(campaign_router, "live_analysis_will_run", return_value=True),
            patch.object(
                campaign_router,
                "resolve_campaign_analyses",
                side_effect=mutate_product,
            ),
        ):
            response = self.client.post(
                "/api/v1/campaigns/recommend",
                headers=headers,
                json=payload,
            )

        self.assertEqual(409, response.status_code, response.text)
        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            run = session.exec(
                select(AnalysisRun)
                .where(
                    AnalysisRun.product_id == UUID(product["id"]),
                    AnalysisRun.trigger_source == "campaign",
                )
                .order_by(AnalysisRun.created_at.desc())
            ).first()
            reservations = session.exec(
                select(func.count()).select_from(UsageEvent).where(
                    UsageEvent.business_id == business_id,
                    UsageEvent.metric == "campaign_recommendation_reservation",
                )
            ).one()
        self.assertEqual("stale_input_discarded", run.error_code)
        self.assertEqual(654, run.provider_latency_ms)
        self.assertEqual(0, reservations)

    def test_unsupported_persisted_analysis_contract_does_not_break_history(self) -> None:
        owner = self._register_business("legacy-analysis-contract")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        product = self._create_lego_product(owner)
        headers = self._headers(owner)
        uploaded = self.client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"image": ("product.jpg", self._image_bytes(), "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        provider_result = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                self._campaign_payload(product["id"])["image_analysis"]
            ),
            source="provider",
        )
        with patch.object(
            product_router,
            "resolve_product_image_analysis",
            return_value=provider_result,
        ):
            analyzed = self.client.post(
                f"/api/v1/products/{product['id']}/analysis",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(200, analyzed.status_code, analyzed.text)
        with Session(engine) as session:
            run = session.get(AnalysisRun, UUID(analyzed.json()["analysis_run_id"]))
            run.contract_version = "0.9"
            session.add(run)
            session.commit()

        history = self.client.get(
            f"/api/v1/products/{product['id']}/analyses?limit=1",
            headers=headers,
        )

        self.assertEqual(200, history.status_code, history.text)
        self.assertEqual("unsupported_contract", history.json()[0]["source"])
        self.assertIsNone(history.json()[0]["image_analysis"])
        self.assertIn("desteklenmeyen", history.json()[0]["warnings"][-1])

        demo_payload = self._campaign_payload(product["id"])
        campaign_resolution = CampaignAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput.model_validate(
                demo_payload["image_analysis"]
            ),
            ml_prediction=CampaignMLPredictionInput.model_validate(
                demo_payload["ml_prediction"]
            ),
            sources={"image_analysis": "provider", "ml_prediction": "provider"},
        )
        live_payload = {
            key: value
            for key, value in demo_payload.items()
            if key not in {"image_analysis", "ml_prediction"}
        }
        live_payload["demo_mode"] = False
        with patch.object(
            campaign_router,
            "resolve_campaign_analyses",
            return_value=campaign_resolution,
        ) as campaign_provider:
            campaign = self.client.post(
                "/api/v1/campaigns/recommend",
                headers=headers,
                json=live_payload,
            )
        self.assertEqual(200, campaign.status_code, campaign.text)
        campaign_url = campaign_provider.call_args.args[3]
        self.assertIn("/api/v1/provider-images/", campaign_url)
        self.assertIn("signature=", campaign_url)

    def test_model_training_consent_is_explicit_versioned_and_revocable(self) -> None:
        registration = self._register_business("training-consent")
        headers = self._headers(registration)

        default = self.client.get(
            "/api/v1/privacy/model-training-consent", headers=headers
        )
        implicit = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={"granted": True},
        )
        consent_version = default.json()["policy_version"]
        consent_hash = default.json()["notice_sha256"]
        granted = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={
                "granted": True,
                "acknowledged": True,
                "policy_version": consent_version,
                "notice_sha256": consent_hash,
            },
        )
        duplicate = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={
                "granted": True,
                "acknowledged": True,
                "policy_version": consent_version,
                "notice_sha256": consent_hash,
            },
        )
        revoked = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={"granted": False},
        )

        self.assertEqual(200, default.status_code, default.text)
        self.assertFalse(default.json()["granted"])
        self.assertEqual(422, implicit.status_code, implicit.text)
        self.assertTrue(granted.json()["granted"])
        self.assertEqual(granted.json()["decided_at"], duplicate.json()["decided_at"])
        self.assertFalse(revoked.json()["granted"])
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            events = list(
                session.exec(
                    select(ModelTrainingConsentEvent)
                    .where(ModelTrainingConsentEvent.business_id == business_id)
                    .order_by(ModelTrainingConsentEvent.created_at)
                ).all()
            )
            activity_count = session.exec(
                select(func.count()).select_from(ActivityLog).where(
                    ActivityLog.business_id == business_id,
                    ActivityLog.action.like("privacy.model_training_consent_%"),
                )
            ).one()
        self.assertEqual(["granted", "revoked"], [event.decision for event in events])
        self.assertEqual(2, activity_count)

    def test_model_training_consent_requires_the_exact_current_notice(self) -> None:
        registration = self._register_business("training-consent-version")
        headers = self._headers(registration)
        current = self.client.get(
            "/api/v1/privacy/model-training-consent", headers=headers
        ).json()

        stale_post = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={
                "granted": True,
                "acknowledged": True,
                "policy_version": "2026-01-01-old",
                "notice_sha256": "0" * 64,
            },
        )
        self.assertEqual(409, stale_post.status_code, stale_post.text)
        self.assertEqual(
            "CONSENT_POLICY_CHANGED", stale_post.json()["detail"]["code"]
        )

        granted = self.client.post(
            "/api/v1/privacy/model-training-consent",
            headers=headers,
            json={
                "granted": True,
                "acknowledged": True,
                "policy_version": current["policy_version"],
                "notice_sha256": current["notice_sha256"],
            },
        )
        self.assertEqual(200, granted.status_code, granted.text)
        self.assertTrue(granted.json()["granted"])

        with (
            patch.object(
                privacy_router,
                "MODEL_TRAINING_POLICY_VERSION",
                "2099-01-01-v2",
            ),
            patch.object(
                privacy_router,
                "MODEL_TRAINING_NOTICE_SHA256",
                "f" * 64,
            ),
            patch.object(
                privacy_service,
                "MODEL_TRAINING_POLICY_VERSION",
                "2099-01-01-v2",
            ),
            patch.object(
                privacy_service,
                "MODEL_TRAINING_NOTICE_SHA256",
                "f" * 64,
            ),
        ):
            rolled = self.client.get(
                "/api/v1/privacy/model-training-consent", headers=headers
            )
            business_id = UUID(registration["account"]["workspaces"][0]["id"])
            with Session(engine) as session:
                accepted_for_training = privacy_service.training_consent_is_granted(
                    session, business_id
                )

        self.assertEqual(200, rolled.status_code, rolled.text)
        self.assertFalse(rolled.json()["granted"])
        self.assertTrue(rolled.json()["renewal_required"])
        self.assertIsNone(rolled.json()["decided_at"])
        self.assertFalse(accepted_for_training)

    def test_product_creation_idempotency_survives_login_retries(self) -> None:
        registration = self._register_business("product-idempotent")
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        headers = {
            **self._headers(registration),
            "Idempotency-Key": "product-network-retry-0001",
        }
        payload = {
            "name": "Tekil Ağ Ürünü",
            "category": "Test",
            "price": "199.00",
            "cost": "90.00",
            "stock": 48,
        }

        first = self.client.post(
            "/api/v1/products", headers=headers, json=payload
        )
        login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": registration["account"]["email"],
                "password": "StrongPass123!",
            },
        )
        replay_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}",
            "X-Business-ID": str(business_id),
            "Idempotency-Key": "product-network-retry-0001",
        }
        replay = self.client.post(
            "/api/v1/products", headers=replay_headers, json=payload
        )
        conflict = self.client.post(
            "/api/v1/products",
            headers=replay_headers,
            json={**payload, "stock": 47},
        )

        self.assertEqual(201, first.status_code, first.text)
        self.assertEqual(200, login.status_code, login.text)
        self.assertEqual(200, replay.status_code, replay.text)
        self.assertEqual(first.json(), replay.json())
        self.assertEqual(409, conflict.status_code, conflict.text)
        self.assertNotIn("creation_request_key_hash", first.json())
        self.assertNotIn("creation_request_fingerprint", first.json())

        updated = self.client.patch(
            f"/api/v1/products/{first.json()['id']}",
            headers=replay_headers,
            json={"stock": 12},
        )
        replay_after_update = self.client.post(
            "/api/v1/products", headers=replay_headers, json=payload
        )
        deleted = self.client.delete(
            f"/api/v1/products/{first.json()['id']}", headers=replay_headers
        )
        replay_after_delete = self.client.post(
            "/api/v1/products", headers=replay_headers, json=payload
        )

        self.assertEqual(200, updated.status_code, updated.text)
        self.assertEqual(12, updated.json()["stock"])
        self.assertEqual(200, replay_after_update.status_code, replay_after_update.text)
        self.assertEqual(first.json(), replay_after_update.json())
        self.assertEqual(204, deleted.status_code, deleted.text)
        self.assertEqual(200, replay_after_delete.status_code, replay_after_delete.text)
        self.assertEqual(first.json(), replay_after_delete.json())
        with Session(engine) as session:
            product_count = session.exec(
                select(func.count()).select_from(Product).where(
                    Product.business_id == business_id
                )
            ).one()
            activity_count = session.exec(
                select(func.count()).select_from(ActivityLog).where(
                    ActivityLog.business_id == business_id,
                    ActivityLog.action == "product.created",
                )
            ).one()
            request_count = session.exec(
                select(func.count())
                .select_from(ProductCreationRequest)
                .where(ProductCreationRequest.business_id == business_id)
            ).one()
        self.assertEqual(0, product_count)
        self.assertEqual(1, activity_count)
        self.assertEqual(1, request_count)

    def test_concurrent_product_creation_idempotency_returns_one_snapshot(
        self,
    ) -> None:
        registration = self._register_business("product-idempotency-race")
        business_id = UUID(registration["account"]["workspaces"][0]["id"])
        headers = {
            **self._headers(registration),
            "Idempotency-Key": "product-concurrent-retry-0001",
        }
        payload = {
            "name": "Eş Zamanlı Tekil Ürün",
            "category": "Test",
            "price": "149.00",
            "cost": "75.00",
            "stock": 20,
        }

        def create_product(_: int):
            return self.client.post(
                "/api/v1/products", headers=headers, json=payload
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(create_product, (1, 2)))

        self.assertEqual([200, 201], sorted(item.status_code for item in responses))
        self.assertEqual(responses[0].json(), responses[1].json())
        with Session(engine) as session:
            product_count = session.exec(
                select(func.count()).select_from(Product).where(
                    Product.business_id == business_id
                )
            ).one()
            request_count = session.exec(
                select(func.count())
                .select_from(ProductCreationRequest)
                .where(ProductCreationRequest.business_id == business_id)
            ).one()
        self.assertEqual(1, product_count)
        self.assertEqual(1, request_count)

    def test_businesses_cannot_see_each_others_products(self) -> None:
        first = self._register_business("first")
        second = self._register_business("second")
        first_headers = self._headers(first)
        second_headers = self._headers(second)

        created = self.client.post(
            "/api/v1/products",
            headers=first_headers,
            json={
                "name": "Birinci İşletmenin Ürünü",
                "category": "Test",
                "price": 100,
                "cost": 50,
                "stock": 5,
            },
        )
        product_id = created.json()["id"]

        second_list = self.client.get("/api/v1/products", headers=second_headers)
        second_detail = self.client.get(
            f"/api/v1/products/{product_id}", headers=second_headers
        )
        self.assertEqual([], second_list.json())
        self.assertEqual(404, second_detail.status_code)

    def test_team_invitation_idempotency_replays_the_same_link(self) -> None:
        owner = self._register_business("invite-idempotent-owner")
        member = self._register_individual("invite-idempotent-member")
        headers = {
            **self._headers(owner),
            "Idempotency-Key": "team-invitation-network-retry-0001",
        }
        payload = {"email": member["account"]["email"], "role": "viewer"}

        first = self.client.post(
            "/api/v1/team/invitations", headers=headers, json=payload
        )
        replay = self.client.post(
            "/api/v1/team/invitations", headers=headers, json=payload
        )

        self.assertEqual(201, first.status_code, first.text)
        self.assertEqual(201, replay.status_code, replay.text)
        self.assertEqual(first.json()["id"], replay.json()["id"])
        self.assertEqual(first.json()["invite_token"], replay.json()["invite_token"])
        self.assertEqual(first.json()["invite_link"], replay.json()["invite_link"])
        with Session(engine) as session:
            count = session.exec(
                select(func.count()).select_from(TeamInvitation).where(
                    TeamInvitation.business_id
                    == UUID(owner["account"]["workspaces"][0]["id"])
                )
            ).one()
        self.assertEqual(1, count)

        conflict = self.client.post(
            "/api/v1/team/invitations",
            headers=headers,
            json={**payload, "role": "editor"},
        )
        self.assertEqual(409, conflict.status_code, conflict.text)

    def test_viewer_invitation_shared_pool_limit_and_admin_transfer(self) -> None:
        owner = self._register_business("team-owner")
        member = self._register_individual("team-member")
        owner_headers = self._headers(owner)
        business_id = owner["account"]["workspaces"][0]["id"]

        product_response = self.client.post(
            "/api/v1/products",
            headers=owner_headers,
            json={
                "name": "Ortak Havuz Ürünü",
                "category": "Test",
                "price": 120,
                "cost": 70,
                "stock": 4,
            },
        )
        self.assertEqual(201, product_response.status_code)
        product_id = product_response.json()["id"]

        invite_response = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={
                "email": member["account"]["email"],
                "role": "viewer",
            },
        )
        self.assertEqual(201, invite_response.status_code, invite_response.text)
        token = invite_response.json()["invite_token"]
        self.assertTrue(
            invite_response.json()["invite_link"].endswith(f"/invite/{token}")
        )

        member_auth = {
            "Authorization": f"Bearer {member['access_token']}"
        }
        unverified_accept = self.client.post(
            "/api/v1/team/invitations/accept",
            headers=member_auth,
            json={"token": token},
        )
        self.assertEqual(403, unverified_accept.status_code)
        self._verify_channel(member, "email")
        accept_response = self.client.post(
            "/api/v1/team/invitations/accept",
            headers=member_auth,
            json={"token": token},
        )
        self.assertEqual(200, accept_response.status_code, accept_response.text)
        self.assertEqual("viewer", accept_response.json()["role"])
        repeated_accept = self.client.post(
            "/api/v1/team/invitations/accept",
            headers=member_auth,
            json={"token": token},
        )
        wrong_user_retry = self.client.post(
            "/api/v1/team/invitations/accept",
            headers={"Authorization": f"Bearer {owner['access_token']}"},
            json={"token": token},
        )
        self.assertEqual(200, repeated_accept.status_code, repeated_accept.text)
        self.assertEqual(accept_response.json(), repeated_accept.json())
        self.assertEqual(403, wrong_user_retry.status_code, wrong_user_retry.text)

        viewer_headers = {
            **member_auth,
            "X-Business-ID": business_id,
        }
        viewer_list = self.client.get("/api/v1/products", headers=viewer_headers)
        viewer_create = self.client.post(
            "/api/v1/products",
            headers=viewer_headers,
            json={
                "name": "İzinsiz Ürün",
                "category": "Test",
                "price": 10,
                "cost": 5,
                "stock": 1,
            },
        )
        self.assertEqual(200, viewer_list.status_code)
        self.assertTrue(any(item["id"] == product_id for item in viewer_list.json()))
        self.assertEqual(403, viewer_create.status_code)

        member_id = member["account"]["id"]
        role_update = self.client.patch(
            f"/api/v1/team/members/{member_id}",
            headers=owner_headers,
            json={"role": "editor"},
        )
        repeated_role_update = self.client.patch(
            f"/api/v1/team/members/{member_id}",
            headers=owner_headers,
            json={"role": "editor"},
        )
        self_role_update = self.client.patch(
            f"/api/v1/team/members/{member_id}",
            headers=viewer_headers,
            json={"role": "viewer"},
        )
        admin_role_update = self.client.patch(
            f"/api/v1/team/members/{owner['account']['id']}",
            headers=owner_headers,
            json={"role": "viewer"},
        )
        invalid_role_update = self.client.patch(
            f"/api/v1/team/members/{member_id}",
            headers=owner_headers,
            json={"role": "admin"},
        )
        editor_product_update = self.client.patch(
            f"/api/v1/products/{product_id}",
            headers=viewer_headers,
            json={"stock": 3},
        )
        self.assertEqual(200, role_update.status_code, role_update.text)
        self.assertEqual("editor", role_update.json()["role"])
        self.assertEqual(200, repeated_role_update.status_code)
        self.assertEqual(403, self_role_update.status_code)
        self.assertEqual(409, admin_role_update.status_code)
        self.assertEqual(422, invalid_role_update.status_code)
        self.assertEqual(3, editor_product_update.json()["stock"])

        with Session(engine) as session:
            role_activity_count = session.exec(
                select(func.count()).select_from(ActivityLog).where(
                    ActivityLog.business_id == UUID(business_id),
                    ActivityLog.action == "team.member_role_updated",
                    ActivityLog.entity_id == UUID(member_id),
                )
            ).one()
        self.assertEqual(1, role_activity_count)

        limit_response = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={"email": self._unique_email("third"), "role": "editor"},
        )
        self.assertEqual(403, limit_response.status_code)

        blocked_transfer = self.client.post(
            "/api/v1/team/admin-transfer",
            headers=owner_headers,
            json={"new_admin_user_id": member_id},
        )
        self.assertEqual(409, blocked_transfer.status_code, blocked_transfer.text)

        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        transfer_response = self.client.post(
            "/api/v1/team/admin-transfer",
            headers=owner_headers,
            json={"new_admin_user_id": member_id},
        )
        self.assertEqual(200, transfer_response.status_code, transfer_response.text)
        roles = {item["user_id"]: item["role"] for item in transfer_response.json()}
        self.assertEqual("admin", roles[member_id])
        self.assertEqual("editor", roles[owner["account"]["id"]])

        old_admin_delete = self.client.delete(
            f"/api/v1/products/{product_id}", headers=owner_headers
        )
        new_admin_delete = self.client.delete(
            f"/api/v1/products/{product_id}", headers=viewer_headers
        )
        self.assertEqual(403, old_admin_delete.status_code)
        self.assertEqual(204, new_admin_delete.status_code)

    def test_pending_invitations_can_be_listed_and_cancelled_without_token_leak(
        self,
    ) -> None:
        owner = self._register_business("pending-invite-owner")
        member = self._register_individual("pending-invite-member")
        headers = self._headers(owner)
        created = self.client.post(
            "/api/v1/team/invitations",
            headers=headers,
            json={"email": member["account"]["email"], "role": "viewer"},
        )
        self.assertEqual(201, created.status_code, created.text)
        invitation_id = created.json()["id"]
        raw_token = created.json()["invite_token"]

        pending = self.client.get("/api/v1/team/invitations", headers=headers)
        self.assertEqual(200, pending.status_code, pending.text)
        self.assertEqual(1, len(pending.json()))
        listed = pending.json()[0]
        self.assertEqual(invitation_id, listed["id"])
        self.assertEqual("pending", listed["status"])
        self.assertNotIn("invite_token", listed)
        self.assertNotIn("invite_link", listed)
        self.assertNotIn("token_hash", listed)

        cancelled = self.client.delete(
            f"/api/v1/team/invitations/{invitation_id}",
            headers=headers,
        )
        repeated_cancel = self.client.delete(
            f"/api/v1/team/invitations/{invitation_id}",
            headers=headers,
        )
        self.assertEqual(204, cancelled.status_code, cancelled.text)
        self.assertEqual(404, repeated_cancel.status_code, repeated_cancel.text)
        self.assertEqual(
            [],
            self.client.get("/api/v1/team/invitations", headers=headers).json(),
        )

        self._verify_channel(member, "email")
        blocked_accept = self.client.post(
            "/api/v1/team/invitations/accept",
            headers={"Authorization": f"Bearer {member['access_token']}"},
            json={"token": raw_token},
        )
        self.assertEqual(404, blocked_accept.status_code, blocked_accept.text)

        replacement = self.client.post(
            "/api/v1/team/invitations",
            headers=headers,
            json={"email": member["account"]["email"], "role": "editor"},
        )
        self.assertEqual(201, replacement.status_code, replacement.text)
        self.assertNotEqual(invitation_id, replacement.json()["id"])

        with Session(engine) as session:
            stored = session.get(TeamInvitation, UUID(invitation_id))
            cancellation_activity = session.exec(
                select(ActivityLog).where(
                    ActivityLog.business_id == UUID(
                        owner["account"]["workspaces"][0]["id"]
                    ),
                    ActivityLog.action == "team.invitation_cancelled",
                    ActivityLog.entity_id == UUID(invitation_id),
                )
            ).first()
        self.assertIsNotNone(stored)
        self.assertEqual("cancelled", stored.status)
        self.assertIsNotNone(cancellation_activity)

    def test_editor_can_change_products_but_cannot_manage_team_or_delete(self) -> None:
        owner = self._register_business("editor-owner")
        editor = self._register_individual("editor-member")
        owner_headers = self._headers(owner)
        business_id = owner["account"]["workspaces"][0]["id"]
        invite = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={"email": editor["account"]["email"], "role": "editor"},
        )
        editor_auth = {"Authorization": f"Bearer {editor['access_token']}"}
        self._verify_channel(editor, "email")
        accepted = self.client.post(
            "/api/v1/team/invitations/accept",
            headers=editor_auth,
            json={"token": invite.json()["invite_token"]},
        )
        self.assertEqual(200, accepted.status_code)

        editor_headers = {**editor_auth, "X-Business-ID": business_id}
        created = self.client.post(
            "/api/v1/products",
            headers=editor_headers,
            json={
                "name": "Editör Ürünü",
                "category": "Test",
                "price": 80,
                "cost": 40,
                "stock": 3,
            },
        )
        updated = self.client.patch(
            f"/api/v1/products/{created.json()['id']}",
            headers=editor_headers,
            json={"stock": 2},
        )
        deleted = self.client.delete(
            f"/api/v1/products/{created.json()['id']}", headers=editor_headers
        )
        team_invite = self.client.post(
            "/api/v1/team/invitations",
            headers=editor_headers,
            json={"email": self._unique_email("unauthorized"), "role": "viewer"},
        )
        business_settings = self.client.patch(
            "/api/v1/business/settings",
            headers=editor_headers,
            json={"default_profit_target_percentage": 10},
        )
        pending_invitations = self.client.get(
            "/api/v1/team/invitations",
            headers=editor_headers,
        )
        cancel_invitation = self.client.delete(
            f"/api/v1/team/invitations/{uuid4()}",
            headers=editor_headers,
        )

        self.assertEqual(201, created.status_code)
        self.assertEqual(2, updated.json()["stock"])
        self.assertEqual(403, deleted.status_code)
        self.assertEqual(403, team_invite.status_code)
        self.assertEqual(403, business_settings.status_code)
        self.assertEqual(403, pending_invitations.status_code)
        self.assertEqual(403, cancel_invitation.status_code)

    def test_business_settings_are_admin_managed_and_feed_campaign_defaults(
        self,
    ) -> None:
        owner = self._register_business("settings-owner")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)

        defaults = self.client.get("/api/v1/business/settings", headers=headers)
        self.assertEqual(200, defaults.status_code, defaults.text)
        self.assertEqual(0, float(defaults.json()["default_profit_target_percentage"]))
        self.assertEqual(
            30,
            float(defaults.json()["max_automatic_discount_percentage"]),
        )

        updated = self.client.patch(
            "/api/v1/business/settings",
            headers=headers,
            json={
                "default_profit_target_percentage": 15,
                "max_automatic_discount_percentage": 12,
            },
        )
        self.assertEqual(200, updated.status_code, updated.text)
        self.assertEqual(15, float(updated.json()["default_profit_target_percentage"]))
        self.assertEqual(
            12,
            float(updated.json()["max_automatic_discount_percentage"]),
        )

        product = self._create_lego_product(
            owner,
            profit_target_percentage=25,
        )
        recommendation = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=self._campaign_payload(product["id"]),
        )
        self.assertEqual(200, recommendation.status_code, recommendation.text)
        effective = recommendation.json()["effective_settings"]
        self.assertEqual(25, effective["profit_target_percentage"])
        self.assertEqual(12, effective["max_automatic_discount_percentage"])

        inherited_product = self._create_lego_product(owner)
        inherited_payload = self._campaign_payload(inherited_product["id"])
        inherited = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json=inherited_payload,
        )
        request_override = self.client.post(
            "/api/v1/campaigns/recommend",
            headers=headers,
            json={**inherited_payload, "profit_target_percentage": -10},
        )
        self.assertEqual(200, inherited.status_code, inherited.text)
        self.assertEqual(200, request_override.status_code, request_override.text)
        self.assertEqual(
            15,
            inherited.json()["effective_settings"]["profit_target_percentage"],
        )
        self.assertEqual(
            -10,
            request_override.json()["effective_settings"][
                "profit_target_percentage"
            ],
        )

        for invalid_payload in (
            {},
            {"default_profit_target_percentage": None},
            {"default_profit_target_percentage": -51},
            {"max_automatic_discount_percentage": 101},
            {"unknown": 1},
        ):
            invalid = self.client.patch(
                "/api/v1/business/settings",
                headers=headers,
                json=invalid_payload,
            )
            self.assertEqual(422, invalid.status_code, invalid.text)

        with Session(engine) as session:
            activity = session.exec(
                select(ActivityLog).where(
                    ActivityLog.business_id == UUID(
                        owner["account"]["workspaces"][0]["id"]
                    ),
                    ActivityLog.action == "business.settings_updated",
                )
            ).first()
        self.assertIsNotNone(activity)

    def test_cors_preflight_allows_configured_web_origin(self) -> None:
        response = self.client.options(
            "/api/v1/products",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(
            "http://localhost:3000",
            response.headers.get("access-control-allow-origin"),
        )

    def test_whitespace_and_explicit_null_fields_return_422(self) -> None:
        invalid_registration = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self._unique_email("blank-name"),
                "password": "StrongPass123!",
                "display_name": "   ",
                "registration_type": "individual",
            },
        )
        self.assertEqual(422, invalid_registration.status_code)

        owner = self._register_business("validation-owner")
        headers = self._headers(owner)
        invalid_product = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "   ",
                "category": "Test",
                "price": 100,
                "cost": 50,
                "stock": 1,
            },
        )
        self.assertEqual(422, invalid_product.status_code)

        product = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Doğrulama Ürünü",
                "category": "Test",
                "price": 100,
                "cost": 50,
                "stock": 1,
            },
        ).json()
        for field_name in ("name", "category", "price", "cost", "stock"):
            response = self.client.patch(
                f"/api/v1/products/{product['id']}",
                headers=headers,
                json={field_name: None},
            )
            self.assertEqual(422, response.status_code, (field_name, response.text))

    def test_expired_pending_invitation_can_be_recreated(self) -> None:
        owner = self._register_business("expired-invite-owner")
        headers = self._headers(owner)
        email = self._unique_email("expired-invite")
        first = self.client.post(
            "/api/v1/team/invitations",
            headers=headers,
            json={"email": email, "role": "viewer"},
        )
        self.assertEqual(201, first.status_code, first.text)

        invitation_id = UUID(first.json()["id"])
        with Session(engine) as session:
            invitation = session.get(TeamInvitation, invitation_id)
            invitation.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            session.add(invitation)
            session.commit()

        second = self.client.post(
            "/api/v1/team/invitations",
            headers=headers,
            json={"email": email, "role": "editor"},
        )
        self.assertEqual(201, second.status_code, second.text)
        self.assertNotEqual(first.json()["id"], second.json()["id"])
        with Session(engine) as session:
            old_invitation = session.get(TeamInvitation, invitation_id)
            self.assertEqual("expired", old_invitation.status)

    def test_plan_seed_reconciles_existing_values(self) -> None:
        with Session(engine) as session:
            free_plan = session.get(PlanDefinition, "free")
            free_plan.product_limit = 999
            free_plan.team_member_limit = 999
            session.add(free_plan)
            session.commit()
            seed_plans(session)
            session.expire_all()
            reconciled = session.get(PlanDefinition, "free")
            self.assertEqual(10, reconciled.product_limit)
            self.assertEqual(2, reconciled.team_member_limit)

    def test_foreign_keys_and_campaign_workspace_match(self) -> None:
        first = self._register_business("campaign-first")
        second = self._register_business("campaign-second")
        first_headers = self._headers(first)
        product_response = self.client.post(
            "/api/v1/products",
            headers=first_headers,
            json={
                "name": "Kampanyalı Ürün",
                "category": "Test",
                "price": 100,
                "cost": 40,
                "stock": 2,
            },
        )
        self.assertEqual(201, product_response.status_code, product_response.text)
        product_id = UUID(product_response.json()["id"])
        first_business_id = UUID(first["account"]["workspaces"][0]["id"])
        second_business_id = UUID(second["account"]["workspaces"][0]["id"])

        with Session(engine) as session:
            if engine.dialect.name == "sqlite":
                foreign_keys = session.exec(text("PRAGMA foreign_keys")).one()
                self.assertEqual((1,), foreign_keys)
            session.add(
                Campaign(
                    business_id=second_business_id,
                    product_id=product_id,
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()
            session.add(
                Campaign(
                    business_id=first_business_id,
                    product_id=product_id,
                )
            )
            session.commit()

        delete_response = self.client.delete(
            f"/api/v1/products/{product_id}", headers=first_headers
        )
        self.assertEqual(409, delete_response.status_code, delete_response.text)

    def test_active_admin_uniqueness_is_database_enforced(self) -> None:
        owner = self._register_business("admin-constraint-owner")
        member = self._register_individual("admin-constraint-member")
        owner_headers = self._headers(owner)
        invite = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={"email": member["account"]["email"], "role": "viewer"},
        )
        self._verify_channel(member, "email")
        accepted = self.client.post(
            "/api/v1/team/invitations/accept",
            headers={"Authorization": f"Bearer {member['access_token']}"},
            json={"token": invite.json()["invite_token"]},
        )
        self.assertEqual(200, accepted.status_code, accepted.text)

        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        member_id = UUID(member["account"]["id"])
        with Session(engine) as session:
            membership = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == business_id,
                    BusinessMembership.user_id == member_id,
                )
            ).one()
            membership.role = "admin"
            session.add(membership)
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

    def test_request_image_upload_is_private_versioned_and_removable(self) -> None:
        owner = self._register_business("request-image")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        request = self._create_service_request_for_owner(owner, "request-image")
        headers = self._headers(owner)
        image_bytes = self._image_bytes(size=(1280, 960))

        uploaded = self.client.post(
            f"/api/v1/service-requests/{request['id']}/images",
            headers=headers,
            files={"image": ("telefon.jpg", image_bytes, "image/jpeg")},
        )
        self.assertEqual(200, uploaded.status_code, uploaded.text)
        body = uploaded.json()
        self.assertEqual(1, body["version_number"])
        self.assertEqual(1280, body["width_pixels"])
        self.assertEqual(960, body["height_pixels"])
        self.assertNotIn("storage_locator", body)
        self.assertNotIn("content_sha256", body)

        content = self.client.get(
            f"/api/v1/service-requests/{request['id']}/images/{body['id']}/content",
            headers=headers,
        )
        self.assertEqual(200, content.status_code, content.text)
        self.assertEqual("nosniff", content.headers["x-content-type-options"])

        duplicate = self.client.post(
            f"/api/v1/service-requests/{request['id']}/images",
            headers=headers,
            files={"image": ("tekrar.jpg", image_bytes, "image/jpeg")},
        )
        self.assertEqual(body["id"], duplicate.json()["id"])

        outsider = self._register_business("request-image-outsider")
        hidden = self.client.get(
            f"/api/v1/service-requests/{request['id']}/images/{body['id']}/content",
            headers=self._headers(outsider),
        )
        self.assertEqual(404, hidden.status_code, hidden.text)

        with Session(engine) as session:
            version = session.get(RequestImage, UUID(body["id"]))
            self.assertIsNotNone(version)
            path = stored_image_path(version.storage_locator)
            signed_url = provider_request_image_url(version)
        signed_parts = urlsplit(signed_url)
        signed_query = parse_qs(signed_parts.query)
        self.assertTrue(
            provider_signature_is_valid(
                version,
                expires=int(signed_query["expires"][0]),
                signature=signed_query["signature"][0],
                purpose="service_request",
            )
        )
        self.assertFalse(
            provider_signature_is_valid(
                version,
                expires=int(signed_query["expires"][0]),
                signature=signed_query["signature"][0],
                purpose="product",
            )
        )
        provider_content = self.client.get(signed_parts.path + "?" + signed_parts.query)
        self.assertEqual(200, provider_content.status_code, provider_content.text)

        removed = self.client.delete(
            f"/api/v1/service-requests/{request['id']}/images/current",
            headers=headers,
        )
        self.assertEqual(204, removed.status_code, removed.text)
        self.assertFalse(path.exists())
        with Session(engine) as session:
            removed_version = session.get(RequestImage, UUID(body["id"]))
            self.assertIsNotNone(removed_version.storage_deleted_at)
        after_remove = self.client.get(
            f"/api/v1/service-requests/{request['id']}/images",
            headers=headers,
        )
        self.assertFalse(after_remove.json()[0]["is_current"])
        removed_content = self.client.get(
            f"/api/v1/service-requests/{request['id']}/images/{body['id']}/content",
            headers=headers,
        )
        self.assertEqual(404, removed_content.status_code, removed_content.text)

        replacement = self.client.post(
            f"/api/v1/service-requests/{request['id']}/images",
            headers=headers,
            files={
                "image": (
                    "yenisi.png",
                    self._image_bytes("PNG", color=(180, 80, 20), size=(1280, 960)),
                    "image/png",
                )
            },
        )
        self.assertEqual(200, replacement.status_code, replacement.text)
        self.assertEqual(2, replacement.json()["version_number"])

    def test_request_image_validation_rejects_unsafe_inputs(self) -> None:
        owner = self._register_business("request-image-invalid")
        request = self._create_service_request_for_owner(owner, "request-image-invalid")
        headers = self._headers(owner)
        endpoint = f"/api/v1/service-requests/{request['id']}/images"

        corrupt = self.client.post(
            endpoint,
            headers=headers,
            files={"image": ("bozuk.jpg", b"not-an-image", "image/jpeg")},
        )
        too_small = self.client.post(
            endpoint,
            headers=headers,
            files={
                "image": (
                    "kucuk.png",
                    self._image_bytes("PNG", size=(639, 480)),
                    "image/png",
                )
            },
        )
        wrong_mime = self.client.post(
            endpoint,
            headers=headers,
            files={
                "image": (
                    "yanlis.jpg",
                    self._image_bytes("PNG", size=(640, 480)),
                    "image/jpeg",
                )
            },
        )
        unsupported = self.client.post(
            endpoint,
            headers=headers,
            files={"image": ("belge.pdf", b"%PDF-1.7", "application/pdf")},
        )
        oversized = self.client.post(
            endpoint,
            headers=headers,
            files={"image": ("buyuk.jpg", b"x" * (9 * 1024 * 1024 + 1), "image/jpeg")},
        )

        self.assertEqual(422, corrupt.status_code, corrupt.text)
        self.assertEqual(422, too_small.status_code, too_small.text)
        self.assertIn("640×480", too_small.text)
        self.assertEqual(422, wrong_mime.status_code, wrong_mime.text)
        self.assertEqual(422, unsupported.status_code, unsupported.text)
        self.assertEqual(413, oversized.status_code, oversized.text)

    def test_request_image_assessment_persists_real_scores_and_safe_failure(self) -> None:
        owner = self._register_business("request-assessment")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        request = self._create_service_request_for_owner(owner, "request-assessment")
        headers = self._headers(owner)
        uploaded = self.client.post(
            f"/api/v1/service-requests/{request['id']}/images",
            headers=headers,
            files={
                "image": (
                    "net.jpg",
                    self._image_bytes(size=(1280, 960)),
                    "image/jpeg",
                )
            },
        )
        image_id = uploaded.json()["id"]
        successful_resolution = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput(
                photo_quality_score=75,
                light_score=70,
                sharpness_score=80,
                background_score=74,
                product_visibility_score=82,
            ),
            source="provider",
            model_versions={"cv": "heuristic-test-1"},
            provider_latency_ms=14,
        )
        with patch.object(
            request_image_router,
            "resolve_cv_image_analysis",
            return_value=successful_resolution,
        ):
            assessed = self.client.post(
                f"/api/v1/service-requests/{request['id']}/images/{image_id}/assessments",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(201, assessed.status_code, assessed.text)
        result = assessed.json()
        self.assertEqual("completed", result["status"])
        self.assertEqual(70, result["light_score"])
        self.assertEqual(80, result["sharpness_score"])
        self.assertEqual(100, result["resolution_score"])
        self.assertEqual(83, result["total_quality_score"])
        self.assertTrue(result["photo_sufficient"])
        self.assertIn("otomatik hasar tespiti değildir", result["damage_visibility_summary"])

        failed_resolution = ProductImageAnalysisResolution(
            image_analysis=None,
            source="provider_failed",
            warnings=("Analiz servisine ulaşılamadı.",),
            provider_latency_ms=25,
        )
        with patch.object(
            request_image_router,
            "resolve_cv_image_analysis",
            return_value=failed_resolution,
        ):
            failed = self.client.post(
                f"/api/v1/service-requests/{request['id']}/images/{image_id}/assessments",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertEqual(201, failed.status_code, failed.text)
        failure = failed.json()
        self.assertEqual("failed", failure["status"])
        self.assertIsNone(failure["total_quality_score"])
        self.assertIsNone(failure["photo_sufficient"])
        self.assertEqual("provider_failed", failure["error_code"])

        persisted_request = self.client.get(
            f"/api/v1/service-requests/{request['id']}",
            headers=headers,
        )
        self.assertEqual("NEW", persisted_request.json()["status"])
        history = self.client.get(
            f"/api/v1/service-requests/{request['id']}/image-assessments",
            headers=headers,
        )
        self.assertEqual(2, len(history.json()))
        with Session(engine) as session:
            self.assertEqual(
                2,
                session.exec(
                    select(func.count()).select_from(ImageAssessment).where(
                        ImageAssessment.service_request_id == UUID(request["id"])
                    )
                ).one(),
            )

    def test_service_catalog_crud_seed_and_tenant_isolation(self) -> None:
        owner = self._register_business("catalog-owner")
        headers = self._headers(owner)
        seeded = self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        repeated = self.client.post(
            "/api/v1/service-catalog/seed-defaults",
            headers=headers,
        )
        self.assertEqual(200, seeded.status_code, seeded.text)
        self.assertEqual(7, len(seeded.json()))
        self.assertEqual(7, len(repeated.json()))

        created = self.client.post(
            "/api/v1/service-catalog",
            headers=headers,
            json={
                "device_type": "SMARTPHONE",
                "brand": "Apple",
                "model": "iPhone 13",
                "fault_category": "SCREEN_DAMAGE",
                "service_name": "iPhone 13 ekran değişimi",
                "minimum_price": 2600,
                "maximum_price": 4200,
                "minimum_duration_minutes": 60,
                "maximum_duration_minutes": 120,
                "required_part": "Uyumlu ekran modülü",
                "is_active": True,
            },
        )
        self.assertEqual(201, created.status_code, created.text)
        item_id = created.json()["id"]
        duplicate = self.client.post(
            "/api/v1/service-catalog",
            headers=headers,
            json={
                key: value
                for key, value in created.json().items()
                if key
                in {
                    "device_type",
                    "brand",
                    "model",
                    "fault_category",
                    "service_name",
                    "minimum_price",
                    "maximum_price",
                    "minimum_duration_minutes",
                    "maximum_duration_minutes",
                    "required_part",
                    "is_active",
                }
            },
        )
        self.assertEqual(409, duplicate.status_code, duplicate.text)

        updated = self.client.patch(
            f"/api/v1/service-catalog/{item_id}",
            headers=headers,
            json={"minimum_price": 2750, "maximum_price": 4300},
        )
        self.assertEqual(200, updated.status_code, updated.text)
        self.assertEqual("2750.00", updated.json()["minimum_price"])

        outsider = self._register_business("catalog-outsider")
        hidden = self.client.get(
            f"/api/v1/service-catalog/{item_id}",
            headers=self._headers(outsider),
        )
        self.assertEqual(404, hidden.status_code, hidden.text)

        deleted = self.client.delete(
            f"/api/v1/service-catalog/{item_id}",
            headers=headers,
        )
        self.assertEqual(204, deleted.status_code, deleted.text)
        active = self.client.get("/api/v1/service-catalog", headers=headers)
        all_items = self.client.get(
            "/api/v1/service-catalog?include_inactive=true",
            headers=headers,
        )
        self.assertFalse(any(item["id"] == item_id for item in active.json()))
        self.assertTrue(any(item["id"] == item_id for item in all_items.json()))

    def test_estimation_and_quotation_are_idempotent_editable_and_immutable(self) -> None:
        owner = self._register_business("quote-normal")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        request = self._create_service_request_for_owner(owner, "quote-normal")
        analysis_headers = {**headers, "Idempotency-Key": "quote-analysis-key-0001"}

        analyzed = self.client.post(
            f"/api/v1/service-requests/{request['id']}/analyze",
            headers=analysis_headers,
        )
        replayed = self.client.post(
            f"/api/v1/service-requests/{request['id']}/analyze",
            headers=analysis_headers,
        )
        self.assertEqual(201, analyzed.status_code, analyzed.text)
        self.assertEqual(200, replayed.status_code, replayed.text)
        self.assertEqual(analyzed.json()["id"], replayed.json()["id"])
        estimation = analyzed.json()
        self.assertEqual("model", estimation["catalog_match_level"])
        self.assertEqual("2200.00", estimation["minimum_price"])
        self.assertEqual("3600.00", estimation["maximum_price"])
        self.assertEqual("low", estimation["safety_level"])
        self.assertFalse(estimation["requires_manual_review"])

        quote_headers = {**headers, "Idempotency-Key": "quotation-create-key-0001"}
        quotation = self.client.post(
            f"/api/v1/service-requests/{request['id']}/quotations",
            headers=quote_headers,
            json={"estimation_id": estimation["id"]},
        )
        quotation_replay = self.client.post(
            f"/api/v1/service-requests/{request['id']}/quotations",
            headers=quote_headers,
            json={"estimation_id": estimation["id"]},
        )
        self.assertEqual(201, quotation.status_code, quotation.text)
        self.assertEqual(200, quotation_replay.status_code, quotation_replay.text)
        self.assertEqual(quotation.json()["id"], quotation_replay.json()["id"])
        self.assertIn("Ön teklif tutarı", quotation.json()["message"])

        null_message = self.client.patch(
            f"/api/v1/quotations/{quotation.json()['id']}",
            headers=headers,
            json={"message": None},
        )
        self.assertEqual(422, null_message.status_code, null_message.text)

        custom_message = "Müşteriyle görüşülen özel teklif metni değişmeden kalmalıdır."
        edited = self.client.patch(
            f"/api/v1/quotations/{quotation.json()['id']}",
            headers=headers,
            json={
                "quoted_price": 3100,
                "quoted_duration_minutes": 105,
                "message": custom_message,
            },
        )
        self.assertEqual(200, edited.status_code, edited.text)
        self.assertEqual(custom_message, edited.json()["message"])

        second_analysis = self.client.post(
            f"/api/v1/service-requests/{request['id']}/analyze",
            headers={**headers, "Idempotency-Key": "quote-analysis-key-0002"},
        )
        self.assertEqual(201, second_analysis.status_code, second_analysis.text)
        self.assertNotEqual(estimation["id"], second_analysis.json()["id"])
        persisted_quote = self.client.get(
            f"/api/v1/quotations/{quotation.json()['id']}",
            headers=headers,
        )
        persisted_request = self.client.get(
            f"/api/v1/service-requests/{request['id']}",
            headers=headers,
        )
        self.assertEqual(custom_message, persisted_quote.json()["message"])
        self.assertEqual("3100.00", persisted_quote.json()["quoted_price"])
        self.assertEqual("QUOTATION_CREATED", persisted_request.json()["status"])
        with Session(engine) as session:
            self.assertEqual(
                2,
                session.exec(
                    select(func.count()).select_from(Estimation).where(
                        Estimation.service_request_id == UUID(request["id"])
                    )
                ).one(),
            )
            self.assertEqual(
                1,
                session.exec(
                    select(func.count()).select_from(Quotation).where(
                        Quotation.service_request_id == UUID(request["id"])
                    )
                ).one(),
            )

    def test_workflow_state_machine_records_history_and_rejects_skips(self) -> None:
        owner = self._register_business("workflow-status")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        request = self._create_service_request_for_owner(owner, "workflow-status")

        skipped = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "COMPLETED"},
        )
        self.assertEqual(409, skipped.status_code, skipped.text)
        self.assertEqual("INVALID_STATUS_TRANSITION", skipped.json()["error"]["code"])

        analyzed = self.client.post(
            f"/api/v1/service-requests/{request['id']}/analyze",
            headers={**headers, "Idempotency-Key": "workflow-status-analysis"},
        )
        self.assertEqual(201, analyzed.status_code, analyzed.text)
        quotation = self.client.post(
            f"/api/v1/service-requests/{request['id']}/quotations",
            headers={**headers, "Idempotency-Key": "workflow-status-quotation"},
            json={"estimation_id": analyzed.json()["id"]},
        )
        self.assertEqual(201, quotation.status_code, quotation.text)

        pii_note = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={
                "status": "WAITING_CUSTOMER_APPROVAL",
                "note": "Müşteri +905551112233 numarasından arandı.",
            },
        )
        self.assertEqual(422, pii_note.status_code, pii_note.text)
        self.assertEqual("STATUS_NOTE_CONTAINS_PII", pii_note.json()["error"]["code"])

        waiting = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "WAITING_CUSTOMER_APPROVAL", "note": "Teklif iletildi."},
        )
        approved = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "APPROVED", "note": "Müşteri onayladı."},
        )
        self.assertEqual(200, waiting.status_code, waiting.text)
        self.assertEqual(200, approved.status_code, approved.text)

        history = self.client.get(
            f"/api/v1/service-requests/{request['id']}/status-history",
            headers=headers,
        )
        self.assertEqual(200, history.status_code, history.text)
        self.assertEqual(
            [
                "NEW",
                "ANALYZED",
                "QUOTATION_CREATED",
                "WAITING_CUSTOMER_APPROVAL",
                "APPROVED",
            ],
            [item["new_status"] for item in history.json()],
        )
        persisted_quote = self.client.get(
            f"/api/v1/quotations/{quotation.json()['id']}", headers=headers
        )
        self.assertEqual("approved", persisted_quote.json()["status"])

    def test_appointment_conflict_returns_alternatives_and_allows_touching_boundary(
        self,
    ) -> None:
        owner = self._register_business("appointment-conflict")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        requests = [
            self._create_service_request_for_owner(
                owner,
                f"appointment-conflict-{index}",
                payload_overrides={"preferred_time": "09:00:00"},
            )
            for index in range(3)
        ]
        for index, request in enumerate(requests):
            self._approve_service_request(
                owner,
                request,
                f"appointment-conflict-{index}",
            )

        assignee_id = owner["account"]["id"]
        suggestions = self.client.post(
            "/api/v1/appointments/suggestions",
            headers=headers,
            json={
                "service_request_id": requests[0]["id"],
                "assigned_user_id": assignee_id,
            },
        )
        self.assertEqual(200, suggestions.status_code, suggestions.text)
        self.assertEqual(3, len(suggestions.json()))
        first_slot = suggestions.json()[0]
        local_start = datetime.fromisoformat(first_slot["starts_at"]).astimezone(
            ZoneInfo("Europe/Istanbul")
        )
        self.assertGreaterEqual(local_start.hour, 9)
        self.assertEqual(0, local_start.minute % 30)

        created = self.client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "service_request_id": requests[0]["id"],
                "assigned_user_id": assignee_id,
                "starts_at": first_slot["starts_at"],
            },
        )
        self.assertEqual(201, created.status_code, created.text)

        conflict = self.client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "service_request_id": requests[1]["id"],
                "assigned_user_id": assignee_id,
                "starts_at": first_slot["starts_at"],
            },
        )
        self.assertEqual(409, conflict.status_code, conflict.text)
        self.assertEqual("APPOINTMENT_CONFLICT", conflict.json()["error"]["code"])
        self.assertEqual(3, len(conflict.json()["error"]["details"]["alternatives"]))

        touching = self.client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "service_request_id": requests[2]["id"],
                "assigned_user_id": assignee_id,
                "starts_at": created.json()["ends_at"],
            },
        )
        self.assertEqual(201, touching.status_code, touching.text)
        self.assertEqual(created.json()["ends_at"], touching.json()["starts_at"])

    def test_work_order_progress_actuals_and_persistence(self) -> None:
        owner = self._register_business("work-order-flow")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        request = self._create_service_request_for_owner(
            owner,
            "work-order-flow",
            payload_overrides={"preferred_time": "09:00:00"},
        )
        self._approve_service_request(owner, request, "work-order-flow")
        suggestions = self.client.post(
            "/api/v1/appointments/suggestions",
            headers=headers,
            json={"service_request_id": request["id"]},
        )
        self.assertEqual(200, suggestions.status_code, suggestions.text)
        slot = suggestions.json()[0]
        scheduled = self.client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "service_request_id": request["id"],
                "assigned_user_id": slot["assigned_user_id"],
                "starts_at": slot["starts_at"],
                "notes": "Cihaz kabul masasında teslim alınacak.",
            },
        )
        self.assertEqual(201, scheduled.status_code, scheduled.text)

        work_orders = self.client.get("/api/v1/work-orders", headers=headers)
        self.assertEqual(200, work_orders.status_code, work_orders.text)
        work_order = next(
            item
            for item in work_orders.json()
            if item["service_request_id"] == request["id"]
        )
        for target in ("IN_PROGRESS", "WAITING_FOR_PART", "IN_PROGRESS"):
            changed = self.client.patch(
                f"/api/v1/service-requests/{request['id']}/status",
                headers=headers,
                json={"status": target},
            )
            self.assertEqual(200, changed.status_code, changed.text)

        incomplete = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "COMPLETED"},
        )
        self.assertEqual(409, incomplete.status_code, incomplete.text)
        self.assertEqual("WORK_ORDER_ACTUALS_REQUIRED", incomplete.json()["error"]["code"])

        actuals = self.client.patch(
            f"/api/v1/work-orders/{work_order['id']}",
            headers=headers,
            json={
                "actual_price": 3150,
                "actual_duration_minutes": 125,
                "notes": "Ekran modülü değiştirildi ve cihaz test edildi.",
            },
        )
        self.assertEqual(200, actuals.status_code, actuals.text)
        completed = self.client.patch(
            f"/api/v1/service-requests/{request['id']}/status",
            headers=headers,
            json={"status": "COMPLETED", "note": "Servis tamamlandı."},
        )
        self.assertEqual(200, completed.status_code, completed.text)

        persisted = self.client.get(
            f"/api/v1/work-orders/{work_order['id']}", headers=headers
        )
        self.assertEqual(200, persisted.status_code, persisted.text)
        self.assertEqual("COMPLETED", persisted.json()["status"])
        self.assertEqual("3150.00", persisted.json()["actual_price"])
        self.assertEqual(125, persisted.json()["actual_duration_minutes"])
        appointment = self.client.get(
            f"/api/v1/appointments/{scheduled.json()['id']}", headers=headers
        )
        self.assertEqual("completed", appointment.json()["status"])

        dashboard = self.client.get("/api/v1/dashboard/summary", headers=headers)
        self.assertEqual(200, dashboard.status_code, dashboard.text)
        self.assertEqual(1, dashboard.json()["completed_jobs"])
        self.assertEqual(1, dashboard.json()["today_completed_jobs"])
        self.assertEqual("actual", dashboard.json()["revenue_kind"])
        self.assertEqual("3150.00", dashboard.json()["revenue_amount"])

        recent = self.client.get(
            "/api/v1/dashboard/recent-requests?limit=1", headers=headers
        )
        self.assertEqual(200, recent.status_code, recent.text)
        self.assertEqual(request["id"], recent.json()[0]["id"])

        outsider = self._register_business("work-order-outsider")
        hidden = self.client.get(
            f"/api/v1/work-orders/{work_order['id']}",
            headers=self._headers(outsider),
        )
        self.assertEqual(404, hidden.status_code, hidden.text)

    def test_dashboard_is_empty_and_tenant_scoped_for_new_business(self) -> None:
        owner = self._register_business("dashboard-empty")
        headers = self._headers(owner)

        summary = self.client.get("/api/v1/dashboard/summary", headers=headers)
        self.assertEqual(200, summary.status_code, summary.text)
        self.assertEqual(
            {
                "today_appointments": 0,
                "pending_requests": 0,
                "quotations_sent": 0,
                "in_progress_jobs": 0,
                "completed_jobs": 0,
                "today_completed_jobs": 0,
                "revenue_amount": "0.00",
                "revenue_kind": "none",
                "today_actual_revenue": "0.00",
                "today_estimated_revenue": "0.00",
            },
            summary.json(),
        )
        today = self.client.get("/api/v1/dashboard/today", headers=headers)
        self.assertEqual(200, today.status_code, today.text)
        self.assertEqual([], today.json()["upcoming_appointments"])
        recent = self.client.get(
            "/api/v1/dashboard/recent-requests", headers=headers
        )
        self.assertEqual(200, recent.status_code, recent.text)
        self.assertEqual([], recent.json())

    def test_dashboard_marks_quotation_revenue_as_estimated(self) -> None:
        owner = self._register_business("dashboard-estimated")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)
        request = self._create_service_request_for_owner(owner, "dashboard-estimated")
        self._approve_service_request(owner, request, "dashboard-estimated")
        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        starts_at = datetime(2026, 8, 4, 8, 0, tzinfo=timezone.utc)

        with Session(engine) as session:
            session.add(
                Appointment(
                    business_id=business_id,
                    service_request_id=UUID(request["id"]),
                    assigned_user_id=UUID(owner["account"]["id"]),
                    created_by_user_id=UUID(owner["account"]["id"]),
                    starts_at=starts_at,
                    ends_at=starts_at + timedelta(minutes=90),
                )
            )
            session.commit()
            summary = read_dashboard_summary(
                session,
                business_id,
                now_utc=datetime(2026, 8, 4, 7, 0, tzinfo=timezone.utc),
            )

        self.assertEqual(1, summary.today_appointments)
        self.assertEqual("estimated", summary.revenue_kind)
        self.assertGreater(summary.revenue_amount, 0)
        self.assertEqual(Decimal("0.00"), summary.today_actual_revenue)

    def test_demo_seed_is_idempotent_and_covers_three_scenarios(self) -> None:
        email = self._unique_email("teklifos-demo-seed")
        password = secrets.token_urlsafe(24)
        with patch.dict(
            os.environ,
            {
                "TEKLIFOS_DEMO_EMAIL": email,
                "TEKLIFOS_DEMO_PASSWORD": password,
            },
        ):
            with Session(engine) as session:
                first = seed_demo_workspace(session)
            with Session(engine) as session:
                second = seed_demo_workspace(session)

        self.assertEqual(first["business_id"], second["business_id"])
        self.assertEqual(first["service_request_ids"], second["service_request_ids"])
        self.assertEqual(3, len(first["service_request_ids"]))
        business_id = UUID(str(first["business_id"]))
        with Session(engine) as session:
            requests = session.exec(
                select(ServiceRequest).where(ServiceRequest.business_id == business_id)
            ).all()
            customers = session.exec(
                select(Customer).where(Customer.business_id == business_id)
            ).all()
            catalog = session.exec(
                select(ServiceCatalogItem).where(
                    ServiceCatalogItem.business_id == business_id
                )
            ).all()
        self.assertEqual(3, len(requests))
        self.assertEqual(3, len(customers))
        self.assertEqual(7, len(catalog))
        by_fault = {item.fault_category: item for item in requests}
        self.assertTrue(by_fault["BATTERY_ISSUE"].battery_swelling)
        self.assertEqual("ANALYZED", by_fault["BATTERY_ISSUE"].status)
        self.assertEqual("ANALYZED", by_fault["OTHER"].status)

    def test_estimation_handles_missing_catalog_liquid_risk_and_bad_photo(self) -> None:
        no_catalog_owner = self._register_business("estimate-no-catalog")
        self._verify_channel(no_catalog_owner, "email")
        self._verify_channel(no_catalog_owner, "phone")
        no_catalog_request = self._create_service_request_for_owner(
            no_catalog_owner,
            "estimate-no-catalog",
        )
        no_catalog = self.client.post(
            f"/api/v1/service-requests/{no_catalog_request['id']}/analyze",
            headers={
                **self._headers(no_catalog_owner),
                "Idempotency-Key": "no-catalog-analysis-0001",
            },
        )
        self.assertEqual(201, no_catalog.status_code, no_catalog.text)
        self.assertEqual("none", no_catalog.json()["catalog_match_level"])
        self.assertIsNone(no_catalog.json()["minimum_price"])
        self.assertTrue(no_catalog.json()["requires_manual_review"])

        owner = self._register_business("estimate-risk")
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        headers = self._headers(owner)
        self.client.post("/api/v1/service-catalog/seed-defaults", headers=headers)

        liquid = self._create_service_request_for_owner(owner, "estimate-liquid")
        liquid_update = self.client.patch(
            f"/api/v1/service-requests/{liquid['id']}",
            headers=headers,
            json={"fault_category": "LIQUID_CONTACT", "liquid_contact": True},
        )
        self.assertEqual(200, liquid_update.status_code, liquid_update.text)
        liquid_result = self.client.post(
            f"/api/v1/service-requests/{liquid['id']}/analyze",
            headers={**headers, "Idempotency-Key": "liquid-analysis-key-0001"},
        )
        self.assertEqual(201, liquid_result.status_code, liquid_result.text)
        self.assertEqual("fault", liquid_result.json()["catalog_match_level"])
        self.assertIsNone(liquid_result.json()["minimum_price"])
        liquid_quote = self.client.post(
            f"/api/v1/service-requests/{liquid['id']}/quotations",
            headers={**headers, "Idempotency-Key": "liquid-quote-key-0001"},
            json={"estimation_id": liquid_result.json()["id"]},
        )
        self.assertIsNone(liquid_quote.json()["quoted_price"])
        self.assertNotIn("Ön teklif tutarı", liquid_quote.json()["message"])

        battery = self._create_service_request_for_owner(owner, "estimate-battery")
        battery_update = self.client.patch(
            f"/api/v1/service-requests/{battery['id']}",
            headers=headers,
            json={"fault_category": "BATTERY_ISSUE", "battery_swelling": True},
        )
        self.assertEqual(200, battery_update.status_code, battery_update.text)
        battery_result = self.client.post(
            f"/api/v1/service-requests/{battery['id']}/analyze",
            headers={**headers, "Idempotency-Key": "battery-analysis-key-0001"},
        )
        self.assertEqual("critical", battery_result.json()["safety_level"])
        self.assertTrue(
            any("Batarya şişmesi" in warning for warning in battery_result.json()["warnings"])
        )

        blurry = self._create_service_request_for_owner(owner, "estimate-blurry")
        uploaded = self.client.post(
            f"/api/v1/service-requests/{blurry['id']}/images",
            headers=headers,
            files={
                "image": (
                    "blurry.jpg",
                    self._image_bytes(size=(1280, 960)),
                    "image/jpeg",
                )
            },
        )
        low_quality = ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput(
                photo_quality_score=10,
                light_score=10,
                sharpness_score=5,
                background_score=20,
                product_visibility_score=20,
            ),
            source="provider",
            model_versions={"cv": "heuristic-test-low"},
        )
        with patch.object(
            request_image_router,
            "resolve_cv_image_analysis",
            return_value=low_quality,
        ):
            assessed = self.client.post(
                f"/api/v1/service-requests/{blurry['id']}/images/{uploaded.json()['id']}/assessments",
                headers=headers,
                json={"analysis_mode": "fast"},
            )
        self.assertFalse(assessed.json()["photo_sufficient"])
        blurry_result = self.client.post(
            f"/api/v1/service-requests/{blurry['id']}/analyze",
            headers={**headers, "Idempotency-Key": "blurry-analysis-key-0001"},
        )
        self.assertFalse(blurry_result.json()["photo_sufficient"])
        self.assertTrue(blurry_result.json()["requires_manual_review"])
        self.assertTrue(
            any("yetersiz" in warning for warning in blurry_result.json()["warnings"])
        )

    def test_financial_and_quota_bounds_are_database_enforced(self) -> None:
        owner = self._register_business("numeric-db-constraints")
        product = self._create_lego_product(owner)
        business_id = UUID(owner["account"]["workspaces"][0]["id"])

        with Session(engine) as session:
            business = session.get(Business, business_id)
            business.default_profit_target_percentage = Decimal(101)
            session.add(business)
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

            plan = session.get(PlanDefinition, "free")
            plan.team_member_limit = 0
            session.add(plan)
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(
                Product(
                    business_id=business_id,
                    name="Geçersiz Fiyat",
                    category="Test",
                    price=Decimal(-1),
                    cost=Decimal(0),
                    stock=0,
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(
                Campaign(
                    business_id=business_id,
                    product_id=UUID(product["id"]),
                    qr_view_count=-1,
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

    def test_concurrent_product_creates_respect_plan_limit(self) -> None:
        owner = self._register_business("concurrent-products")
        headers = self._headers(owner)
        with Session(engine) as session:
            plan = session.get(PlanDefinition, "free")
            plan.product_limit = 1
            session.add(plan)
            session.commit()

        def create_product(index: int):
            return self.client.post(
                "/api/v1/products",
                headers=headers,
                json={
                    "name": f"Eş Zamanlı Ürün {index}",
                    "category": "Test",
                    "price": 10,
                    "cost": 5,
                    "stock": 1,
                },
            )

        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                responses = list(executor.map(create_product, (1, 2)))
            self.assertEqual([201, 403], sorted(item.status_code for item in responses))
        finally:
            with Session(engine) as session:
                seed_plans(session)

    def test_concurrent_invitations_respect_team_limit(self) -> None:
        owner = self._register_business("concurrent-team")
        headers = self._headers(owner)

        def create_invitation(index: int):
            return self.client.post(
                "/api/v1/team/invitations",
                headers=headers,
                json={
                    "email": self._unique_email(f"concurrent-invite-{index}"),
                    "role": "viewer",
                },
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(create_invitation, (1, 2)))
        self.assertEqual([201, 403], sorted(item.status_code for item in responses))

    def test_concurrent_registrations_atomically_respect_device_hard_limit(self) -> None:
        device_id = "atomic-registration-" + uuid4().hex

        def register(index: int):
            return self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email(f"atomic-register-{index}"),
                    "password": "StrongPass123!",
                    "display_name": f"Atomik Kayıt {index}",
                    "registration_type": "individual",
                },
            )

        with (
            patch.object(abuse_service, "REGISTRATION_DEVICE_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_DEVICE_HARD_LIMIT", 1),
            patch.object(abuse_service, "REGISTRATION_IP_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_IP_HARD_LIMIT", 1001),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            responses = list(executor.map(register, (1, 2)))
        self.assertEqual([201, 429], sorted(item.status_code for item in responses))

    def test_concurrent_registration_with_same_email_returns_conflict(self) -> None:
        email = self._unique_email("atomic-duplicate-email")
        payload = {
            "email": email,
            "password": "StrongPass123!",
            "display_name": "Atomik Aynı E-posta",
            "registration_type": "individual",
        }

        def register(_: int):
            return self.client.post("/api/v1/auth/register", json=payload)

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(register, (1, 2)))

        self.assertEqual([201, 409], sorted(item.status_code for item in responses))
        with Session(engine) as session:
            persisted = session.exec(
                select(func.count()).select_from(UserAccount).where(
                    UserAccount.email == email
                )
            ).one()
        self.assertEqual(1, persisted)

    def test_repeated_rate_limited_registration_uses_one_audit_bucket(self) -> None:
        device_id = "bounded-rate-limit-" + uuid4().hex

        def register(index: int):
            return self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email(f"bounded-rate-{index}"),
                    "password": "StrongPass123!",
                    "display_name": f"Sınırlı Kayıt {index}",
                    "registration_type": "individual",
                },
            )

        with (
            patch.object(abuse_service, "REGISTRATION_DEVICE_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_DEVICE_HARD_LIMIT", 1),
            patch.object(abuse_service, "REGISTRATION_IP_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_IP_HARD_LIMIT", 1001),
        ):
            responses = [register(index) for index in range(10)]

        self.assertEqual(201, responses[0].status_code)
        self.assertTrue(all(item.status_code == 429 for item in responses[1:]))
        device_hash = abuse_service.hash_abuse_signal("device", device_id)
        with Session(engine) as session:
            markers = session.exec(
                select(func.count()).select_from(RegistrationAttempt).where(
                    RegistrationAttempt.device_hash == device_hash,
                    RegistrationAttempt.outcome == "rate_limited",
                )
            ).one()
        self.assertEqual(1, markers)

    def test_expired_abuse_attempts_are_pruned_by_retention_policy(self) -> None:
        now = datetime.now(timezone.utc)
        old_attempt = RegistrationAttempt(
            ip_hash=uuid4().hex,
            device_hash=uuid4().hex,
            outcome="registered",
            created_at=now - timedelta(days=31),
        )
        recent_attempt = RegistrationAttempt(
            ip_hash=uuid4().hex,
            device_hash=uuid4().hex,
            outcome="registered",
            created_at=now - timedelta(days=29),
        )
        old_attempt_id = old_attempt.id
        recent_attempt_id = recent_attempt.id
        with Session(engine) as session:
            session.add(old_attempt)
            session.add(recent_attempt)
            session.commit()
            removed = abuse_service.prune_expired_registration_attempts(
                session,
                now=now,
            )

        self.assertGreaterEqual(removed, 1)
        with Session(engine) as session:
            self.assertIsNone(session.get(RegistrationAttempt, old_attempt_id))
            self.assertIsNotNone(session.get(RegistrationAttempt, recent_attempt_id))

    def test_concurrent_verification_requests_reserve_one_provider_slot(self) -> None:
        registration = self._register_individual("atomic-verification")
        headers = {"Authorization": f"Bearer {registration['access_token']}"}

        def request_verification(_: int):
            return self.client.post(
                "/api/v1/auth/verification/email/request", headers=headers
            )

        with (
            patch.object(verification_service, "VERIFICATION_REQUESTS_PER_HOUR", 1),
            patch.object(
                verification_service,
                "deliver_verification",
                return_value="development-secret",  # secret-scan: allow -- test fixture
            ) as provider,
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            responses = list(executor.map(request_verification, (1, 2)))
        self.assertEqual([200, 429], sorted(item.status_code for item in responses))
        self.assertEqual(1, provider.call_count)

    def test_concurrent_wrong_otp_attempts_cannot_bypass_lockout(self) -> None:
        registration = self._register_business("atomic-wrong-otp")
        auth_headers = {"Authorization": f"Bearer {registration['access_token']}"}
        requested = self.client.post(
            "/api/v1/auth/verification/phone/request", headers=auth_headers
        )
        self.assertEqual(200, requested.status_code, requested.text)

        def submit_wrong(_: int):
            return self.client.post(
                "/api/v1/auth/verification/phone/confirm",
                headers=auth_headers,
                json={"secret": "invalid-otp-code-for-test"},
            )

        with ThreadPoolExecutor(max_workers=10) as executor:
            responses = list(executor.map(submit_wrong, range(10)))
        statuses = sorted(response.status_code for response in responses)
        self.assertEqual(([400] * 5) + ([404] * 5), statuses)
        with Session(engine) as session:
            challenge = session.exec(
                select(VerificationChallenge)
                .where(
                    VerificationChallenge.user_id == UUID(registration["account"]["id"]),
                    VerificationChallenge.channel == "phone",
                )
                .order_by(VerificationChallenge.created_at.desc())
            ).first()
        self.assertEqual(5, challenge.failed_attempts)
        self.assertEqual("locked", challenge.status)

    def test_parallel_email_and_phone_confirmation_activates_free_plan(self) -> None:
        registration = self._register_business("parallel-channel-verification")
        auth_headers = {"Authorization": f"Bearer {registration['access_token']}"}
        email = self.client.post(
            "/api/v1/auth/verification/email/request", headers=auth_headers
        ).json()
        phone = self.client.post(
            "/api/v1/auth/verification/phone/request", headers=auth_headers
        ).json()

        def confirm(channel: str, verification_code: str):
            return self.client.post(
                f"/api/v1/auth/verification/{channel}/confirm",
                headers=auth_headers,
                json={"secret": verification_code},
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            email_future = executor.submit(
                confirm, "email", email["development_secret"]
            )
            phone_future = executor.submit(
                confirm, "phone", phone["development_secret"]
            )
            responses = [email_future.result(), phone_future.result()]
        self.assertTrue(all(response.status_code == 200 for response in responses))
        usage = self.client.get(
            "/api/v1/account/usage", headers=self._headers(registration)
        )
        self.assertEqual(200, usage.status_code, usage.text)
        self.assertEqual("active", usage.json()["subscription_status"])
        self.assertTrue(usage.json()["ai_features_enabled"])

    def test_concurrent_login_attempts_atomically_respect_account_limit(self) -> None:
        email = self._unique_email("atomic-login")
        registered = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPass123!",
                "display_name": "Atomik Giriş",
                "registration_type": "individual",
            },
        )
        self.assertEqual(201, registered.status_code, registered.text)

        def login(_: int):
            return self.client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "wrong-password"},
            )

        with (
            patch.object(abuse_service, "LOGIN_ACCOUNT_HARD_LIMIT", 1),
            patch.object(abuse_service, "LOGIN_IP_HARD_LIMIT", 1000),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            responses = list(executor.map(login, (1, 2)))
        self.assertEqual([401, 429], sorted(item.status_code for item in responses))

    def test_account_login_pressure_does_not_lock_a_different_ip(self) -> None:
        email = self._unique_email("login-ip-scope")

        def request_from(ip: str) -> Request:
            return Request(
                {
                    "type": "http",
                    "http_version": "1.1",
                    "method": "POST",
                    "scheme": "https",
                    "path": "/api/v1/auth/login",
                    "raw_path": b"/api/v1/auth/login",
                    "query_string": b"",
                    "headers": [],
                    "client": (ip, 50000),
                    "server": ("testserver", 443),
                }
            )

        with (
            patch.object(abuse_service, "LOGIN_ACCOUNT_HARD_LIMIT", 2),
            patch.object(abuse_service, "LOGIN_IP_HARD_LIMIT", 1000),
            Session(engine) as session,
        ):
            first_ip = request_from("198.51.100.10")
            for _ in range(2):
                signals = abuse_service.guard_login(session, first_ip, email)
                abuse_service.record_login_result(
                    session, signals, succeeded=False
                )
            with self.assertRaises(HTTPException) as limited:
                abuse_service.guard_login(session, first_ip, email)
            self.assertEqual(429, limited.exception.status_code)

            second_ip = request_from("198.51.100.11")
            allowed = abuse_service.guard_login(session, second_ip, email)
            abuse_service.record_login_result(session, allowed, succeeded=True)

    def test_captcha_provider_outage_does_not_consume_device_quota(self) -> None:
        device_id = "captcha-outage-" + uuid4().hex

        def register(index: int):
            return self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email(f"captcha-outage-{index}"),
                    "password": "StrongPass123!",
                    "display_name": "CAPTCHA Kesinti Testi",
                    "registration_type": "individual",
                    "captcha_token": "provider-token",
                },
            )

        with (
            patch.object(abuse_service, "REGISTRATION_DEVICE_CAPTCHA_THRESHOLD", 0),
            patch.object(abuse_service, "REGISTRATION_DEVICE_HARD_LIMIT", 1),
            patch.object(abuse_service, "REGISTRATION_IP_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_IP_HARD_LIMIT", 1001),
            patch.object(
                abuse_service,
                "verify_captcha",
                side_effect=HTTPException(
                    status_code=503,
                    detail="Turnstile geçici olarak kullanılamıyor.",
                ),
            ),
        ):
            first = register(1)
            retry = register(2)

        self.assertEqual([503, 503], [first.status_code, retry.status_code])

    def test_captcha_prompt_can_be_retried_before_hard_limit(self) -> None:
        device_id = "captcha-retry-" + uuid4().hex

        def register(index: int, captcha_token: str | None = None):
            return self.client.post(
                "/api/v1/auth/register",
                headers={"X-Device-ID": device_id},
                json={
                    "email": self._unique_email(f"captcha-{index}"),
                    "password": "StrongPass123!",
                    "display_name": "CAPTCHA Testi",
                    "registration_type": "individual",
                    "captcha_token": captcha_token,
                },
            )

        def fake_verify(token: str | None, _remote_ip: str, required: bool) -> None:
            if required and token != "valid-token":
                raise HTTPException(
                    status_code=428,
                    detail={"code": "CAPTCHA_REQUIRED"},
                )

        with (
            patch.object(abuse_service, "REGISTRATION_DEVICE_CAPTCHA_THRESHOLD", 2),
            patch.object(abuse_service, "REGISTRATION_DEVICE_HARD_LIMIT", 3),
            patch.object(abuse_service, "REGISTRATION_IP_CAPTCHA_THRESHOLD", 1000),
            patch.object(abuse_service, "REGISTRATION_IP_HARD_LIMIT", 1001),
            patch.object(abuse_service, "verify_captcha", side_effect=fake_verify),
        ):
            first = register(1)
            second = register(2)
            prompted = register(3)
            retried = register(3, "valid-token")
            exhausted = register(4, "valid-token")

        self.assertEqual([201, 201, 428, 201, 429], [
            first.status_code,
            second.status_code,
            prompted.status_code,
            retried.status_code,
            exhausted.status_code,
        ])

    def test_expired_never_verified_email_can_be_registered_again(self) -> None:
        email = self._unique_email("expired-account")
        payload = {
            "email": email,
            "password": "StrongPass123!",
            "display_name": "Eski Bekleyen Hesap",
            "registration_type": "individual",
        }
        first = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(201, first.status_code, first.text)
        old_user_id = UUID(first.json()["account"]["id"])
        with Session(engine) as session:
            old_user = session.get(UserAccount, old_user_id)
            old_user.created_at = datetime.now(timezone.utc) - timedelta(days=2)
            session.add(old_user)
            session.commit()

        payload["display_name"] = "Gerçek Hesap Sahibi"
        second = self.client.post("/api/v1/auth/register", json=payload)
        old_token_response = self.client.get(
            "/api/v1/account/me",
            headers={"Authorization": f"Bearer {first.json()['access_token']}"},
        )
        self.assertEqual(201, second.status_code, second.text)
        self.assertNotEqual(old_user_id, UUID(second.json()["account"]["id"]))
        self.assertEqual(401, old_token_response.status_code)
        with Session(engine) as session:
            old_user = session.get(UserAccount, old_user_id)
            self.assertFalse(old_user.is_active)
            self.assertTrue(old_user.email.endswith("@invalid.esnafos.local"))
            self.assertEqual(email, session.exec(
                select(UserAccount.email).where(
                    UserAccount.id == UUID(second.json()["account"]["id"])
                )
            ).one())

    def test_unverified_phone_does_not_reserve_identity_but_verified_phone_does(self) -> None:
        phone = self._unique_phone()
        first = self._register_business("phone-claim-first", phone)
        second = self._register_business("phone-claim-second", phone)
        self._verify_channel(first, "email")
        self._verify_channel(first, "phone")
        self._verify_channel(second, "email")

        second_headers = {"Authorization": f"Bearer {second['access_token']}"}
        requested = self.client.post(
            "/api/v1/auth/verification/phone/request", headers=second_headers
        )
        conflict = self.client.post(
            "/api/v1/auth/verification/phone/confirm",
            headers=second_headers,
            json={"secret": requested.json()["development_secret"]},
        )
        self.assertEqual(200, requested.status_code, requested.text)
        self.assertEqual(409, conflict.status_code, conflict.text)
        with Session(engine) as session:
            identities = session.exec(select(VerifiedPhoneIdentity)).all()
            second_user = session.get(UserAccount, UUID(second["account"]["id"]))
            self.assertTrue(any(item.user_id == UUID(first["account"]["id"]) for item in identities))
            self.assertIsNone(second_user.phone_verified_at)

    def test_repeated_otp_value_does_not_violate_database_constraint(self) -> None:
        first = self._register_business("otp-collision-first")
        second = self._register_business("otp-collision-second")
        first_headers = {"Authorization": f"Bearer {first['access_token']}"}
        second_headers = {"Authorization": f"Bearer {second['access_token']}"}
        with patch.object(verification_service.secrets, "randbelow", return_value=123456):
            first_request = self.client.post(
                "/api/v1/auth/verification/phone/request", headers=first_headers
            )
            second_request = self.client.post(
                "/api/v1/auth/verification/phone/request", headers=second_headers
            )
        self.assertEqual(200, first_request.status_code, first_request.text)
        self.assertEqual(200, second_request.status_code, second_request.text)
        self.assertEqual("123456", first_request.json()["development_secret"])
        self.assertEqual("123456", second_request.json()["development_secret"])

    def test_provider_failure_is_audited_and_can_be_retried(self) -> None:
        registration = self._register_individual("delivery-failure")
        user_id = UUID(registration["account"]["id"])
        headers = {"Authorization": f"Bearer {registration['access_token']}"}
        with patch.object(
            verification_service,
            "deliver_verification",
            side_effect=HTTPException(status_code=502, detail="provider failed"),
        ):
            failed = self.client.post(
                "/api/v1/auth/verification/email/request", headers=headers
            )
        retry = self.client.post(
            "/api/v1/auth/verification/email/request", headers=headers
        )
        self.assertEqual(502, failed.status_code, failed.text)
        self.assertEqual(200, retry.status_code, retry.text)
        with Session(engine) as session:
            challenges = session.exec(
                select(VerificationChallenge).where(
                    VerificationChallenge.user_id == user_id
                )
            ).all()
            self.assertIn("delivery_failed", {item.status for item in challenges})
            self.assertIn("pending", {item.status for item in challenges})

    def test_failed_resend_does_not_shadow_the_previous_delivered_code(self) -> None:
        registration = self._register_individual("delivery-preserves-old-code")
        headers = {"Authorization": f"Bearer {registration['access_token']}"}
        first = self.client.post(
            "/api/v1/auth/verification/email/request", headers=headers
        )
        self.assertEqual(200, first.status_code, first.text)

        with patch.object(
            verification_service,
            "deliver_verification",
            side_effect=HTTPException(status_code=502, detail="provider failed"),
        ):
            failed_resend = self.client.post(
                "/api/v1/auth/verification/email/request", headers=headers
            )
        self.assertEqual(502, failed_resend.status_code, failed_resend.text)

        confirmed = self.client.post(
            "/api/v1/auth/verification/email/confirm",
            headers=headers,
            json={"secret": first.json()["development_secret"]},
        )
        self.assertEqual(200, confirmed.status_code, confirmed.text)
        self.assertTrue(confirmed.json()["email_verified"])

    def test_login_failures_are_rate_limited_before_password_check(self) -> None:
        email = self._unique_email("login-limit")
        registration = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPass123!",
                "display_name": "Giriş Limit Testi",
                "registration_type": "individual",
            },
        )
        self.assertEqual(201, registration.status_code, registration.text)
        with (
            patch.object(abuse_service, "LOGIN_ACCOUNT_HARD_LIMIT", 2),
            patch.object(abuse_service, "LOGIN_IP_HARD_LIMIT", 1000),
        ):
            first = self.client.post(
                "/api/v1/auth/login", json={"email": email, "password": "wrong-1"}
            )
            second = self.client.post(
                "/api/v1/auth/login", json={"email": email, "password": "wrong-2"}
            )
            limited = self.client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "StrongPass123!"},
            )
        self.assertEqual([401, 401, 429], [
            first.status_code,
            second.status_code,
            limited.status_code,
        ])
        self.assertEqual("900", limited.headers["Retry-After"])

    def test_database_schema_matches_alembic_head(self) -> None:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            differences = compare_metadata(context, SQLModel.metadata)
        self.assertEqual([], differences)

    def test_activity_history_window_and_pagination_follow_plan(self) -> None:
        owner = self._register_business("activity-history")
        headers = self._headers(owner)
        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        owner_id = UUID(owner["account"]["id"])
        old_id = uuid4()
        recent_id = uuid4()
        with Session(engine) as session:
            session.add(
                ActivityLog(
                    id=old_id,
                    business_id=business_id,
                    actor_user_id=owner_id,
                    action="test.old_activity",
                    entity_type="test",
                    created_at=datetime.now(timezone.utc) - timedelta(days=31),
                )
            )
            session.add(
                ActivityLog(
                    id=recent_id,
                    business_id=business_id,
                    actor_user_id=owner_id,
                    action="test.recent_activity",
                    entity_type="test",
                )
            )
            session.commit()

        free_history = self.client.get(
            "/api/v1/activity?limit=100&offset=0", headers=headers
        )
        self.assertEqual(200, free_history.status_code, free_history.text)
        free_ids = {item["id"] for item in free_history.json()}
        self.assertIn(str(recent_id), free_ids)
        self.assertNotIn(str(old_id), free_ids)

        first_page = self.client.get(
            "/api/v1/activity?limit=1&offset=0", headers=headers
        )
        second_page = self.client.get(
            "/api/v1/activity?limit=1&offset=1", headers=headers
        )
        self.assertEqual(1, len(first_page.json()))
        self.assertEqual(1, len(second_page.json()))
        self.assertNotEqual(first_page.json()[0]["id"], second_page.json()[0]["id"])
        self.assertEqual(
            422,
            self.client.get("/api/v1/activity?limit=101", headers=headers).status_code,
        )

        with Session(engine) as session:
            subscription = session.exec(
                select(BusinessSubscription).where(
                    BusinessSubscription.business_id == business_id
                )
            ).one()
            subscription.plan_code = "premium"
            session.add(subscription)
            session.commit()

        premium_history = self.client.get(
            "/api/v1/activity?limit=100&offset=0", headers=headers
        )
        premium_ids = {item["id"] for item in premium_history.json()}
        self.assertIn(str(old_id), premium_ids)

    def test_admin_transfer_and_member_removal_race_preserves_one_admin(self) -> None:
        owner = self._register_business("admin-race-owner")
        member = self._register_individual("admin-race-member")
        owner_headers = self._headers(owner)
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")

        invitation = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={"email": member["account"]["email"], "role": "editor"},
        )
        self._verify_channel(member, "email")
        accepted = self.client.post(
            "/api/v1/team/invitations/accept",
            headers={"Authorization": f"Bearer {member['access_token']}"},
            json={"token": invitation.json()["invite_token"]},
        )
        self.assertEqual(200, accepted.status_code, accepted.text)

        member_id = member["account"]["id"]

        def transfer_admin():
            return self.client.post(
                "/api/v1/team/admin-transfer",
                headers=owner_headers,
                json={"new_admin_user_id": member_id},
            )

        def remove_member():
            return self.client.delete(
                f"/api/v1/team/members/{member_id}", headers=owner_headers
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            transfer_future = executor.submit(transfer_admin)
            remove_future = executor.submit(remove_member)
            statuses = {
                transfer_future.result().status_code,
                remove_future.result().status_code,
            }
        self.assertIn(statuses, ({200, 403}, {204, 404}))

        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            business = session.get(Business, business_id)
            active_admins = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == business_id,
                    BusinessMembership.role == "admin",
                    BusinessMembership.is_active.is_(True),
                )
            ).all()
        self.assertEqual(1, len(active_admins))
        self.assertEqual(business.admin_user_id, active_admins[0].user_id)

    def test_teklifos_customer_and_request_are_tenant_scoped_and_idempotent(
        self,
    ) -> None:
        owner = self._register_business("teklifos-owner")
        other_owner = self._register_business("teklifos-other")
        headers = self._headers(owner)
        other_headers = self._headers(other_owner)
        customer_payload = {
            "full_name": "Demo Customer",
            "phone": "+905551112233",
            "email": "demo.customer@example.com",
            "notes": "Cihaz tesliminde aranacak.",
        }
        customer_headers = {
            **headers,
            "Idempotency-Key": "customer-network-retry-0001",
        }

        created_customer = self.client.post(
            "/api/v1/customers",
            headers=customer_headers,
            json=customer_payload,
        )
        self.assertEqual(201, created_customer.status_code, created_customer.text)
        replayed_customer = self.client.post(
            "/api/v1/customers",
            headers=customer_headers,
            json=customer_payload,
        )
        self.assertEqual(200, replayed_customer.status_code, replayed_customer.text)
        self.assertEqual(created_customer.json(), replayed_customer.json())

        conflict = self.client.post(
            "/api/v1/customers",
            headers=customer_headers,
            json={**customer_payload, "full_name": "Farklı Müşteri"},
        )
        self.assertEqual(409, conflict.status_code, conflict.text)
        self.assertEqual(
            "IDEMPOTENCY_KEY_CONFLICT", conflict.json()["error"]["code"]
        )

        customer_id = created_customer.json()["id"]
        hidden_customer = self.client.get(
            f"/api/v1/customers/{customer_id}", headers=other_headers
        )
        self.assertEqual(404, hidden_customer.status_code, hidden_customer.text)
        self.assertEqual("CUSTOMER_NOT_FOUND", hidden_customer.json()["error"]["code"])

        request_payload = self._service_request_payload(customer_id)
        request_headers = {
            **headers,
            "Idempotency-Key": "service-request-network-retry-0001",
        }
        created_request = self.client.post(
            "/api/v1/service-requests",
            headers=request_headers,
            json=request_payload,
        )
        self.assertEqual(201, created_request.status_code, created_request.text)
        self.assertRegex(created_request.json()["tracking_code"], r"^TS-[A-F0-9]{12}$")
        self.assertEqual("NEW", created_request.json()["status"])

        replayed_request = self.client.post(
            "/api/v1/service-requests",
            headers=request_headers,
            json=request_payload,
        )
        self.assertEqual(200, replayed_request.status_code, replayed_request.text)
        self.assertEqual(created_request.json(), replayed_request.json())

        request_id = created_request.json()["id"]
        hidden_request = self.client.get(
            f"/api/v1/service-requests/{request_id}", headers=other_headers
        )
        self.assertEqual(404, hidden_request.status_code, hidden_request.text)
        self.assertEqual(
            "SERVICE_REQUEST_NOT_FOUND", hidden_request.json()["error"]["code"]
        )

        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            customers = session.exec(
                select(Customer).where(Customer.business_id == business_id)
            ).all()
            requests = session.exec(
                select(ServiceRequest).where(ServiceRequest.business_id == business_id)
            ).all()
            records = session.exec(
                select(TeklifosIdempotencyRecord).where(
                    TeklifosIdempotencyRecord.business_id == business_id
                )
            ).all()
            activity = session.exec(
                select(ActivityLog)
                .where(
                    ActivityLog.business_id == business_id,
                    ActivityLog.action == "teklifos.customer.created",
                )
                .order_by(ActivityLog.created_at.desc())
            ).first()
        self.assertEqual(1, len(customers))
        self.assertEqual(1, len(requests))
        self.assertEqual(2, len(records))
        self.assertNotIn(customer_payload["phone"], json.dumps(activity.details))
        self.assertNotIn(customer_payload["full_name"], json.dumps(activity.details))

    def test_teklifos_validation_errors_use_new_error_envelope(self) -> None:
        owner = self._register_business("teklifos-validation")
        headers = {
            **self._headers(owner),
            "Idempotency-Key": "customer-validation-0001",
        }
        invalid_phone = self.client.post(
            "/api/v1/customers",
            headers=headers,
            json={"full_name": "Demo Customer", "phone": "05551112233"},
        )
        self.assertEqual(422, invalid_phone.status_code, invalid_phone.text)
        self.assertEqual("VALIDATION_ERROR", invalid_phone.json()["error"]["code"])
        self.assertTrue(invalid_phone.json()["error"]["details"]["fields"])

        customer = self.client.post(
            "/api/v1/customers",
            headers={
                **self._headers(owner),
                "Idempotency-Key": "customer-validation-0002",
            },
            json={"full_name": "Demo Customer", "phone": "+905551112244"},
        )
        self.assertEqual(201, customer.status_code, customer.text)
        invalid_request = self.client.post(
            "/api/v1/service-requests",
            headers={
                **self._headers(owner),
                "Idempotency-Key": "service-validation-0001",
            },
            json={
                **self._service_request_payload(customer.json()["id"]),
                "customer_description": "Kısa",
            },
        )
        self.assertEqual(422, invalid_request.status_code, invalid_request.text)
        self.assertEqual("VALIDATION_ERROR", invalid_request.json()["error"]["code"])

    def test_teklifos_customer_and_request_updates_preserve_workflow_status(
        self,
    ) -> None:
        owner = self._register_business("teklifos-update")
        base_headers = self._headers(owner)
        customer = self.client.post(
            "/api/v1/customers",
            headers={
                **base_headers,
                "Idempotency-Key": "update-customer-create-0001",
            },
            json={"full_name": "İlk Müşteri", "phone": "+905551112288"},
        )
        self.assertEqual(201, customer.status_code, customer.text)
        customer_id = customer.json()["id"]
        updated_customer = self.client.patch(
            f"/api/v1/customers/{customer_id}",
            headers=base_headers,
            json={"full_name": "Güncel Müşteri", "notes": "Yeni not"},
        )
        self.assertEqual(200, updated_customer.status_code, updated_customer.text)
        self.assertEqual("Güncel Müşteri", updated_customer.json()["full_name"])

        request = self.client.post(
            "/api/v1/service-requests",
            headers={
                **base_headers,
                "Idempotency-Key": "update-request-create-0001",
            },
            json=self._service_request_payload(customer_id),
        )
        self.assertEqual(201, request.status_code, request.text)
        request_id = request.json()["id"]
        updated_request = self.client.patch(
            f"/api/v1/service-requests/{request_id}",
            headers=base_headers,
            json={"brand": " Apple ", "urgent_requested": True},
        )
        self.assertEqual(200, updated_request.status_code, updated_request.text)
        self.assertEqual("Apple", updated_request.json()["brand"])
        self.assertTrue(updated_request.json()["urgent_requested"])
        self.assertEqual("NEW", updated_request.json()["status"])

        forbidden_status_patch = self.client.patch(
            f"/api/v1/service-requests/{request_id}",
            headers=base_headers,
            json={"status": "COMPLETED"},
        )
        self.assertEqual(422, forbidden_status_patch.status_code)
        self.assertEqual(
            "VALIDATION_ERROR", forbidden_status_patch.json()["error"]["code"]
        )
        incompatible_device = self.client.patch(
            f"/api/v1/service-requests/{request_id}",
            headers=base_headers,
            json={"device_type": "LAPTOP", "fault_category": "CAMERA_ISSUE"},
        )
        self.assertEqual(422, incompatible_device.status_code, incompatible_device.text)
        self.assertEqual(
            "VALIDATION_ERROR", incompatible_device.json()["error"]["code"]
        )

    def test_teklifos_viewer_is_read_only_and_editor_can_write(self) -> None:
        owner = self._register_business("teklifos-role-owner")
        viewer = self._register_individual("teklifos-role-viewer")
        owner_headers = self._headers(owner)
        self._verify_channel(owner, "email")
        self._verify_channel(owner, "phone")
        invitation = self.client.post(
            "/api/v1/team/invitations",
            headers=owner_headers,
            json={"email": viewer["account"]["email"], "role": "viewer"},
        )
        self.assertEqual(201, invitation.status_code, invitation.text)
        self._verify_channel(viewer, "email")
        accepted = self.client.post(
            "/api/v1/team/invitations/accept",
            headers={"Authorization": f"Bearer {viewer['access_token']}"},
            json={"token": invitation.json()["invite_token"]},
        )
        self.assertEqual(200, accepted.status_code, accepted.text)
        viewer_headers = {
            "Authorization": f"Bearer {viewer['access_token']}",
            "X-Business-ID": owner["account"]["workspaces"][0]["id"],
        }

        customer = self.client.post(
            "/api/v1/customers",
            headers={
                **owner_headers,
                "Idempotency-Key": "role-owner-customer-0001",
            },
            json={"full_name": "Okunabilir Müşteri", "phone": "+905551112255"},
        )
        self.assertEqual(201, customer.status_code, customer.text)
        self.assertEqual(
            200,
            self.client.get("/api/v1/customers", headers=viewer_headers).status_code,
        )
        forbidden = self.client.post(
            "/api/v1/customers",
            headers={
                **viewer_headers,
                "Idempotency-Key": "role-viewer-customer-0001",
            },
            json={"full_name": "Yasak Müşteri", "phone": "+905551112266"},
        )
        self.assertEqual(403, forbidden.status_code, forbidden.text)
        self.assertEqual("FORBIDDEN", forbidden.json()["error"]["code"])

        viewer_id = UUID(viewer["account"]["id"])
        business_id = UUID(owner["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            membership = session.exec(
                select(BusinessMembership).where(
                    BusinessMembership.business_id == business_id,
                    BusinessMembership.user_id == viewer_id,
                )
            ).one()
            membership.role = "editor"
            session.add(membership)
            session.commit()

        editor_created = self.client.post(
            "/api/v1/customers",
            headers={
                **viewer_headers,
                "Idempotency-Key": "role-editor-customer-0001",
            },
            json={"full_name": "Editör Müşteri", "phone": "+905551112277"},
        )
        self.assertEqual(201, editor_created.status_code, editor_created.text)

    def test_teklifos_catalog_model_is_tenant_bound(self) -> None:
        first = self._register_business("catalog-first")
        second = self._register_business("catalog-second")
        first_business_id = UUID(first["account"]["workspaces"][0]["id"])
        second_business_id = UUID(second["account"]["workspaces"][0]["id"])
        with Session(engine) as session:
            session.add(
                ServiceCatalogItem(
                    business_id=first_business_id,
                    device_type="SMARTPHONE",
                    fault_category="SCREEN_DAMAGE",
                    service_name="Ekran değişimi",
                    minimum_price=Decimal("1200.00"),
                    maximum_price=Decimal("1600.00"),
                    minimum_duration_minutes=45,
                    maximum_duration_minutes=60,
                    required_part="Ekran modülü",
                )
            )
            session.add(
                ServiceCatalogItem(
                    business_id=second_business_id,
                    device_type="LAPTOP",
                    fault_category="SOFTWARE_INSTALLATION",
                    service_name="İşletim sistemi kurulumu",
                    minimum_price=Decimal("500.00"),
                    maximum_price=Decimal("750.00"),
                    minimum_duration_minutes=60,
                    maximum_duration_minutes=120,
                )
            )
            session.commit()
            first_items = session.exec(
                select(ServiceCatalogItem).where(
                    ServiceCatalogItem.business_id == first_business_id
                )
            ).all()
        self.assertEqual(1, len(first_items))
        self.assertEqual("Ekran değişimi", first_items[0].service_name)

        with Session(engine) as session:
            session.add(
                ServiceCatalogItem(
                    business_id=first_business_id,
                    device_type="SMARTPHONE",
                    fault_category="BATTERY_ISSUE",
                    service_name="Geçersiz fiyat aralığı",
                    minimum_price=Decimal("900.00"),
                    maximum_price=Decimal("500.00"),
                    minimum_duration_minutes=30,
                    maximum_duration_minutes=60,
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

            first_customer = Customer(
                business_id=first_business_id,
                full_name="Tenant Müşteri",
                phone="+905551112299",
            )
            session.add(first_customer)
            session.commit()
            session.add(
                ServiceRequest(
                    business_id=second_business_id,
                    customer_id=first_customer.id,
                    tracking_code="TS-CROSSBUS001",
                    device_type="SMARTPHONE",
                    fault_category="SCREEN_DAMAGE",
                    customer_description="Tenant dışı ilişki kurulamaz.",
                    device_operational=True,
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()



    def test_resolve_endpoint_auth(self):
        public_token = uuid4()
        response = self.client.get(f"/api/v1/service-requests/resolve/{public_token}")
        self.assertEqual(401, response.status_code)
        
    def test_teklifos_v2_features_including_resolve_and_idempotency(self):
        # 1. Register business
        owner = self._register_business("v2owner")
        headers = self._headers(owner)
        
        # 2. Create customer
        from uuid import uuid4
        customer_idempotency = uuid4().hex
        cust_res = self.client.post(
            "/api/v1/customers",
            headers={**headers, "Idempotency-Key": customer_idempotency},
            json={
                "full_name": "V2 Test Müşteri",
                "phone": "+905559998877",
            }
        )
        self.assertEqual(201, cust_res.status_code)
        customer_id = cust_res.json()["id"]
        
        # 3. Create service request
        request_idempotency = uuid4().hex
        payload = self._service_request_payload(customer_id)
        req_res = self.client.post(
            "/api/v1/service-requests",
            headers={**headers, "Idempotency-Key": request_idempotency},
            json=payload
        )
        self.assertEqual(201, req_res.status_code)
        request_data = req_res.json()
        request_id = request_data["id"]
        public_token = request_data["public_token"]
        
        # Verify initial status
        self.assertEqual("NEW", request_data.get("status"))
        
        # 4. Resolve endpoint success
        resolve_res = self.client.get(f"/api/v1/service-requests/resolve/{public_token}", headers=headers)
        self.assertEqual(200, resolve_res.status_code)
        self.assertEqual(request_id, resolve_res.json()["request_id"])
        
        # 5. Update request to trigger outbox idempotency & duplicate prevention
        patch_res = self.client.patch(
            f"/api/v1/service-requests/{request_id}/status",
            headers=headers,
            json={"status": "ANALYZED", "note": "Test Note"}
        )
        self.assertEqual(200, patch_res.status_code)
        self.assertEqual("ANALYZED", patch_res.json().get("service_request", {}).get("status"))
        self.assertIn(patch_res.json().get("notification_outcome"), ["QUEUED", "NOT_REQUIRED", "PROCESSING", "FAILED", "SKIPPED_NO_CHANNEL"])
        
        # 6. Tenant isolation
        other_owner = self._register_business("v2other")
        other_headers = self._headers(other_owner)
        resolve_fail = self.client.get(f"/api/v1/service-requests/resolve/{public_token}", headers=other_headers)
        self.assertEqual(404, resolve_fail.status_code)  # Should not find it or 403

if __name__ == "__main__":
    unittest.main()
