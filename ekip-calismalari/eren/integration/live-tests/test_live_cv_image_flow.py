from __future__ import annotations

import json
import os
import secrets
import socket
import tempfile
import threading
import time
import unittest
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import uvicorn
from PIL import Image, ImageDraw


def _listening_socket() -> socket.socket:
    listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listening.bind(("127.0.0.1", 0))
    listening.listen(5)
    return listening


def _sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


class LiveCvImageFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary_directory = tempfile.TemporaryDirectory()
        cls.data_root = Path(cls.temporary_directory.name)
        cls.backend_socket = _listening_socket()
        cls.cv_socket = _listening_socket()
        cls.backend_port = cls.backend_socket.getsockname()[1]
        cls.cv_port = cls.cv_socket.getsockname()[1]
        cls.backend_url = f"http://127.0.0.1:{cls.backend_port}"
        cls.cv_url = f"http://127.0.0.1:{cls.cv_port}"
        cls.token = secrets.token_urlsafe(48)

        os.environ.update(
            {
                "ESNAFOS_APP_ENVIRONMENT": "development",
                "ESNAFOS_DATABASE_URL": _sqlite_url(cls.data_root / "integration.db"),
                "ESNAFOS_PRODUCT_IMAGE_STORAGE_ROOT": str(cls.data_root / "images"),
                "ESNAFOS_PUBLIC_API_URL": cls.backend_url,
                "ESNAFOS_PUBLIC_WEB_URL": "http://localhost:8081",
                "ESNAFOS_ANALYSIS_MODE": "cv_only",
                "ESNAFOS_CV_SERVICE_URL": f"{cls.cv_url}/analyze",
                "ESNAFOS_CV_SERVICE_TOKEN": cls.token,
            }
        )

        from esnafos_backend.main import app as backend_app
        from esnafos_cv.api import create_app
        from esnafos_cv.config import Settings
        from esnafos_cv.image_fetcher import load_image

        cls.loaded_image_urls: list[str] = []

        def recording_image_loader(image_url: str, settings: Settings) -> Image.Image:
            cls.loaded_image_urls.append(image_url)
            return load_image(image_url, settings)

        cv_app = create_app(
            Settings(
                bearer_token=cls.token,
                allowed_image_hosts=("127.0.0.1",),
            ),
            recording_image_loader,
        )
        cls.cv_server, cls.cv_thread = cls._start_server(cv_app, cls.cv_socket)
        cls.backend_server, cls.backend_thread = cls._start_server(
            backend_app,
            cls.backend_socket,
        )
        cls._wait_for_health(f"{cls.cv_url}/health")
        cls._wait_for_health(f"{cls.backend_url}/health")

    @staticmethod
    def _start_server(app, listening_socket: socket.socket):
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="critical", lifespan="on")
        )
        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [listening_socket]},
            daemon=True,
        )
        thread.start()
        return server, thread

    @staticmethod
    def _wait_for_health(url: str) -> None:
        deadline = time.monotonic() + 10
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                with urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        return
            except OSError as exc:  # pragma: no cover - retained for diagnostics
                last_error = exc
            time.sleep(0.05)
        raise RuntimeError(f"Servis sağlık kontrolü başarısız: {url}") from last_error

    @classmethod
    def tearDownClass(cls) -> None:
        for server in (cls.backend_server, cls.cv_server):
            server.should_exit = True
        for thread in (cls.backend_thread, cls.cv_thread):
            thread.join(timeout=5)
        for listening_socket in (cls.backend_socket, cls.cv_socket):
            listening_socket.close()

        from esnafos_backend.database import engine

        engine.dispose()
        cls.temporary_directory.cleanup()
        if cls.backend_thread.is_alive() or cls.cv_thread.is_alive():
            raise RuntimeError("Entegrasyon test servisleri durdurulamadı.")

    @classmethod
    def _request_json(
        cls,
        method: str,
        path: str,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict | list]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request_headers = {"Accept": "application/json", **(headers or {})}
        if body is not None:
            request_headers["Content-Type"] = "application/json"
        request = Request(
            f"{cls.backend_url}{path}",
            data=body,
            headers=request_headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=15) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise AssertionError(
                f"{method} {path} HTTP {exc.code} döndürdü: {detail}"
            ) from exc

    @classmethod
    def _upload_image(
        cls,
        path: str,
        image: bytes,
        headers: dict[str, str],
    ) -> tuple[int, dict]:
        boundary = f"esnafos-{uuid4().hex}"
        prefix = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="image"; filename="lego.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode()
        body = prefix + image + f"\r\n--{boundary}--\r\n".encode()
        request = Request(
            f"{cls.backend_url}{path}",
            data=body,
            headers={
                **headers,
                "Accept": "application/json",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=15) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise AssertionError(
                f"POST {path} HTTP {exc.code} döndürdü: {detail}"
            ) from exc

    @staticmethod
    def _sample_image() -> bytes:
        image = Image.new("RGB", (320, 320), (245, 245, 245))
        ImageDraw.Draw(image).rounded_rectangle(
            (80, 60, 240, 260),
            radius=12,
            fill=(40, 60, 120),
        )
        output = BytesIO()
        image.save(output, format="PNG")
        image.close()
        return output.getvalue()

    def test_uploaded_image_is_fetched_through_signed_backend_url(self) -> None:
        suffix = uuid4().hex[:10]
        status, registration = self._request_json(
            "POST",
            "/api/v1/auth/register",
            {
                "email": f"cv-demo-{suffix}@example.com",
                "password": "StrongPass123!",
                "display_name": "CV Demo Sahibi",
                "registration_type": "business",
                "business_name": "CV Demo İşletmesi",
                "business_sector": "Perakende",
                "business_city": "Ankara",
                "phone_number": f"+90555{uuid4().int % 10_000_000:07d}",
            },
        )
        self.assertEqual(201, status)
        token_header = {"Authorization": f"Bearer {registration['access_token']}"}
        for channel in ("email", "phone"):
            status, requested = self._request_json(
                "POST",
                f"/api/v1/auth/verification/{channel}/request",
                headers=token_header,
            )
            self.assertEqual(200, status)
            status, _ = self._request_json(
                "POST",
                f"/api/v1/auth/verification/{channel}/confirm",
                {"secret": requested["development_secret"]},
                token_header,
            )
            self.assertEqual(200, status)

        workspace_id = registration["account"]["workspaces"][0]["id"]
        workspace_headers = {**token_header, "X-Business-ID": workspace_id}
        status, product = self._request_json(
            "POST",
            "/api/v1/products",
            {
                "name": "Lego Seti",
                "category": "Oyuncak / Yapı Seti",
                "price": 199,
                "cost": 90,
                "stock": 48,
            },
            workspace_headers,
        )
        self.assertEqual(201, status)
        status, _ = self._upload_image(
            f"/api/v1/products/{product['id']}/image",
            self._sample_image(),
            workspace_headers,
        )
        self.assertEqual(200, status)

        status, analysis = self._request_json(
            "POST",
            f"/api/v1/products/{product['id']}/analysis",
            {"analysis_mode": "detailed"},
            workspace_headers,
        )

        self.assertEqual(200, status)
        self.assertEqual("provider", analysis["source"])
        self.assertIsNotNone(analysis["image_analysis"])
        self.assertIsNotNone(analysis["image_analysis"]["framing_score"])
        self.assertTrue(self.loaded_image_urls)
        provider_url = self.loaded_image_urls[-1]
        self.assertIn("/api/v1/provider-images/", provider_url)
        self.assertIn("expires=", provider_url)
        self.assertIn("signature=", provider_url)

        status, history = self._request_json(
            "GET",
            f"/api/v1/products/{product['id']}/analyses?limit=1",
            headers=workspace_headers,
        )
        self.assertEqual(200, status)
        self.assertEqual(analysis["analysis_run_id"], history[0]["analysis_run_id"])
        self.assertEqual("provider", history[0]["source"])


if __name__ == "__main__":
    unittest.main()
