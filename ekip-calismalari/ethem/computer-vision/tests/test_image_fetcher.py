from __future__ import annotations

import unittest
from email.message import Message
from io import BytesIO
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from esnafos_cv.config import Settings
from esnafos_cv.image_fetcher import (
    ImageFetchError,
    _RejectRedirects,
    decode_image,
    load_image,
    validate_image_url,
)
from PIL import Image, ImageDraw

IMAGE_URL = (
    "https://backend.test:8443/api/v1/provider-images/"
    "12345678-1234-1234-1234-123456789abc?expires=1&signature=value"
)


def image_bytes(
    size: tuple[int, int] = (80, 80),
    *,
    image_format: str = "PNG",
) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, "white").save(buffer, format=image_format)
    return buffer.getvalue()


class FakeResponse:
    def __init__(
        self,
        payload: bytes,
        *,
        content_type: str | None = "image/png",
        content_length: str | None = None,
    ) -> None:
        self.payload = payload
        self.headers = Message()
        if content_type is not None:
            self.headers["Content-Type"] = content_type
        if content_length is not None:
            self.headers["Content-Length"] = content_length

    def read(self, limit: int = -1) -> bytes:
        return self.payload if limit < 0 else self.payload[:limit]

    def __enter__(self) -> FakeResponse:  # noqa: PYI034 - Python 3.10 support
        return self

    def __exit__(self, *_args) -> None:
        return None


def strict_settings(**changes) -> Settings:
    values = {
        "bearer_token": "x" * 32,
        "allowed_image_hosts": (),
        "allowed_image_origins": ("https://backend.test:8443",),
        "max_image_bytes": 10_000,
        "max_image_pixels": 10_000,
    }
    values.update(changes)
    return Settings(**values)


class ImageFetcherTests(unittest.TestCase):
    def test_legacy_allowlisted_host_is_accepted_on_the_provider_path(self):
        validate_image_url(
            "https://backend.test/api/v1/provider-images/id?signature=value",
            ("backend.test",),
        )

        with self.assertRaises(ImageFetchError):
            validate_image_url(
                "https://untrusted.test/api/v1/provider-images/id",
                ("backend.test",),
            )

    def test_strict_origin_rejects_wrong_scheme_or_port(self):
        validate_image_url(
            IMAGE_URL,
            (),
            allowed_origins=("https://backend.test:8443",),
        )

        for url in (
            IMAGE_URL.replace("https://", "http://"),
            IMAGE_URL.replace(":8443", ":9443"),
        ):
            with self.subTest(url=url), self.assertRaises(ImageFetchError):
                validate_image_url(
                    url,
                    (),
                    allowed_origins=("https://backend.test:8443",),
                )

    def test_non_provider_paths_and_encoded_traversal_are_rejected(self):
        for url in (
            "https://backend.test:8443/health",
            "https://backend.test:8443/api/v1/provider-images/%2e%2e/health",
        ):
            with self.subTest(url=url), self.assertRaises(ImageFetchError):
                validate_image_url(
                    url,
                    (),
                    allowed_origins=("https://backend.test:8443",),
                )

    def test_credentials_fragments_and_non_http_schemes_are_rejected(self):
        urls = (
            "file:///tmp/image.jpg",
            "https://user:password@backend.test/api/v1/provider-images/id",
            "https://backend.test/api/v1/provider-images/id#fragment",
            "https://[invalid/api/v1/provider-images/id",
        )
        for url in urls:
            with self.subTest(url=url), self.assertRaises(ImageFetchError):
                validate_image_url(url, ("backend.test",))

    def test_valid_image_is_decoded_to_rgb(self):
        result = decode_image(image_bytes(), max_pixels=10_000)

        self.assertEqual("RGB", result.mode)
        self.assertEqual((80, 80), result.size)
        result.close()

    def test_transparent_png_and_webp_are_composited_on_white_background(self):
        for image_format in ("PNG", "WEBP"):
            with self.subTest(image_format=image_format):
                source = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
                ImageDraw.Draw(source).rectangle(
                    (20, 15, 60, 65),
                    fill=(40, 60, 120, 255),
                )
                buffer = BytesIO()
                source.save(
                    buffer,
                    format=image_format,
                    **({"lossless": True} if image_format == "WEBP" else {}),
                )
                source.close()

                result = decode_image(buffer.getvalue(), max_pixels=10_000)

                self.assertEqual((255, 255, 255), result.getpixel((0, 0)))
                self.assertEqual((40, 60, 120), result.getpixel((40, 40)))
                result.close()

    def test_invalid_payload_is_rejected(self):
        with self.assertRaises(ImageFetchError):
            decode_image(b"not-an-image", max_pixels=10_000)

    def test_image_over_pixel_limit_is_rejected_before_loading(self):
        with self.assertRaises(ImageFetchError):
            decode_image(image_bytes(), max_pixels=1_000)

    def test_too_small_and_extreme_aspect_ratio_images_are_rejected(self):
        with self.assertRaises(ImageFetchError):
            decode_image(
                image_bytes((32, 80)),
                max_pixels=10_000,
            )
        with self.assertRaises(ImageFetchError):
            decode_image(
                image_bytes((64, 704)),
                max_pixels=100_000,
            )

    def test_redirect_handler_never_forwards_the_request(self):
        handler = _RejectRedirects()

        self.assertIsNone(
            handler.redirect_request(
                Mock(),
                Mock(),
                302,
                "Found",
                Message(),
                "https://untrusted.test/image.png",
            )
        )

    def test_supported_image_is_loaded_through_strict_origin(self):
        opener = Mock()
        opener.open.return_value = FakeResponse(image_bytes())
        with patch(
            "esnafos_cv.image_fetcher.build_opener",
            return_value=opener,
        ):
            result = load_image(IMAGE_URL, strict_settings())

        self.assertEqual((80, 80), result.size)
        result.close()
        opener.open.assert_called_once()
        _, call_kwargs = opener.open.call_args
        self.assertEqual(
            strict_settings().image_timeout_seconds,
            call_kwargs["timeout"],
        )

    def test_wrong_or_missing_content_type_is_rejected(self):
        for content_type in ("text/plain", None):
            opener = Mock()
            opener.open.return_value = FakeResponse(
                image_bytes(),
                content_type=content_type,
            )
            with (
                self.subTest(content_type=content_type),
                patch(
                    "esnafos_cv.image_fetcher.build_opener",
                    return_value=opener,
                ),
                self.assertRaises(ImageFetchError),
            ):
                load_image(IMAGE_URL, strict_settings())

    def test_oversized_content_length_and_stream_are_rejected(self):
        cases = (
            FakeResponse(
                image_bytes(),
                content_length="10001",
            ),
            FakeResponse(b"x" * 10_001),
        )
        for response in cases:
            opener = Mock()
            opener.open.return_value = response
            with (
                self.subTest(content_length=response.headers.get("Content-Length")),
                patch(
                    "esnafos_cv.image_fetcher.build_opener",
                    return_value=opener,
                ),
                self.assertRaises(ImageFetchError),
            ):
                load_image(IMAGE_URL, strict_settings())

    def test_invalid_content_length_is_rejected(self):
        opener = Mock()
        opener.open.return_value = FakeResponse(
            image_bytes(),
            content_length="-1",
        )
        with (
            patch(
                "esnafos_cv.image_fetcher.build_opener",
                return_value=opener,
            ),
            self.assertRaises(ImageFetchError),
        ):
            load_image(IMAGE_URL, strict_settings())

    def test_timeout_and_http_error_are_mapped_to_safe_fetch_errors(self):
        failures = (
            TimeoutError("slow"),
            HTTPError(IMAGE_URL, 302, "Found", Message(), None),
        )
        for failure in failures:
            opener = Mock()
            opener.open.side_effect = failure
            with (
                self.subTest(failure=type(failure).__name__),
                patch(
                    "esnafos_cv.image_fetcher.build_opener",
                    return_value=opener,
                ),
                self.assertRaises(ImageFetchError),
            ):
                load_image(IMAGE_URL, strict_settings())


if __name__ == "__main__":
    unittest.main()
