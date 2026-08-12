"""Validated local image storage and short-lived provider access URLs."""

from __future__ import annotations

import hmac
import os
import time
import warnings
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Protocol
from urllib.parse import urlencode
from uuid import UUID, uuid4

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from .config import (
    IDENTITY_HMAC_KEY,
    MAX_IMAGE_ASPECT_RATIO,
    MAX_IMAGE_PIXELS,
    MAX_IMAGE_UPLOAD_BYTES,
    MIN_IMAGE_HEIGHT,
    MIN_IMAGE_WIDTH,
    PRODUCT_IMAGE_STORAGE_ROOT,
    PROVIDER_IMAGE_URL_TTL_SECONDS,
    PUBLIC_API_URL,
)

_FORMAT_DETAILS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
_ALLOWED_DECLARED_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/octet-stream",
}


class ImageUploadError(ValueError):
    """A safe validation error that may be shown to an authenticated user."""


class StoredImageVersion(Protocol):
    id: UUID
    storage_locator: str
    content_sha256: str | None


@dataclass(frozen=True)
class PreparedImage:
    content: bytes
    content_type: str
    extension: str
    original_filename: str
    content_sha256: str
    width: int
    height: int


# Kept as an import-compatible alias for the existing product media service.
PreparedProductImage = PreparedImage


def _safe_original_filename(filename: str | None) -> str:
    if not filename:
        return "product-image"
    normalized = Path(filename.replace("\\", "/")).name.strip()
    return (normalized or "product-image")[:255]


async def prepare_image(
    upload: UploadFile,
    *,
    min_width: int = MIN_IMAGE_WIDTH,
    min_height: int = MIN_IMAGE_HEIGHT,
) -> PreparedImage:
    declared_type = (upload.content_type or "").strip().lower()
    if declared_type and declared_type not in _ALLOWED_DECLARED_TYPES:
        raise ImageUploadError("Yalnız JPEG, PNG veya WebP görsel yüklenebilir.")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_IMAGE_UPLOAD_BYTES:
            raise ImageUploadError(
                f"Görsel en fazla {MAX_IMAGE_UPLOAD_BYTES // (1024 * 1024)} MB olabilir."
            )
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw:
        raise ImageUploadError("Boş görsel dosyası yüklenemez.")
    return await run_in_threadpool(
        _normalize_image,
        raw,
        declared_type,
        upload.filename,
        min_width,
        min_height,
    )


async def prepare_product_image(upload: UploadFile) -> PreparedImage:
    """Backward-compatible product image validation entrypoint."""

    return await prepare_image(upload)


def _normalize_image(
    raw: bytes,
    declared_type: str,
    original_filename: str | None,
    min_width: int,
    min_height: int,
) -> PreparedImage:
    """Validate and re-encode CPU-heavy image content outside the event loop."""

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as probe:
                detected_format = (probe.format or "").upper()
                if detected_format not in _FORMAT_DETAILS:
                    raise ImageUploadError(
                        "Dosya içeriği geçerli JPEG, PNG veya WebP değil."
                    )
                detected_type, _ = _FORMAT_DETAILS[detected_format]
                if (
                    declared_type
                    and declared_type != "application/octet-stream"
                    and declared_type != detected_type
                ):
                    raise ImageUploadError(
                        "Bildirilen dosya türü ile görsel içeriği uyuşmuyor."
                    )
                if getattr(probe, "is_animated", False):
                    raise ImageUploadError("Hareketli görseller desteklenmiyor.")
                width, height = probe.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise ImageUploadError("Görsel çözünürlüğü güvenli sınırı aşıyor.")
                probe.verify()

            with Image.open(BytesIO(raw)) as decoded:
                image = ImageOps.exif_transpose(decoded)
                # EXIF orientations 5-8 swap the physical axes. Persist the
                # normalized dimensions, not the pre-transpose container size.
                width, height = image.size
                if width < min_width or height < min_height:
                    raise ImageUploadError(
                        "Görsel en az "
                        f"{min_width}×{min_height} piksel olmalıdır."
                    )
                aspect_ratio = max(width / height, height / width)
                if aspect_ratio > MAX_IMAGE_ASPECT_RATIO:
                    raise ImageUploadError(
                        "Görsel en-boy oranı güvenli sınırı aşıyor."
                    )
                if image.mode not in {"RGB", "RGBA"}:
                    image = image.convert(
                        "RGBA" if "transparency" in image.info else "RGB"
                    )
                if detected_format == "JPEG" and image.mode != "RGB":
                    background = Image.new("RGB", image.size, "white")
                    if image.mode == "RGBA":
                        background.paste(image, mask=image.getchannel("A"))
                    else:
                        background.paste(image)
                    image = background

                normalized = BytesIO()
                save_options: dict[str, object] = {"format": detected_format}
                if detected_format == "JPEG":
                    save_options.update(quality=90, optimize=True)
                elif detected_format == "PNG":
                    save_options.update(optimize=True)
                else:
                    save_options.update(quality=90, method=4)
                image.save(normalized, **save_options)
    except ImageUploadError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise ImageUploadError("Görsel dosyası güvenli biçimde okunamadı.") from exc

    content = normalized.getvalue()
    if len(content) > MAX_IMAGE_UPLOAD_BYTES:
        raise ImageUploadError("Normalize edilen görsel güvenli boyut sınırını aşıyor.")
    content_type, extension = _FORMAT_DETAILS[detected_format]
    return PreparedImage(
        content=content,
        content_type=content_type,
        extension=extension,
        original_filename=_safe_original_filename(original_filename),
        content_sha256=sha256(content).hexdigest(),
        width=width,
        height=height,
    )


def _storage_root() -> Path:
    return PRODUCT_IMAGE_STORAGE_ROOT.resolve()


def product_image_storage_ready() -> bool:
    """Verify that the configured storage root supports durable write and delete."""

    probe: Path | None = None
    try:
        root = _storage_root()
        root.mkdir(parents=True, exist_ok=True)
        probe = root / f".readiness-{uuid4().hex}.tmp"
        with probe.open("xb") as handle:
            handle.write(b"esnafos-ready")
            handle.flush()
            os.fsync(handle.fileno())
        probe.unlink()
    except OSError:
        if probe is not None:
            try:
                probe.unlink(missing_ok=True)
            except OSError:
                pass
        return False
    return True


def _store_image(image: PreparedImage, relative_parent: Path) -> str:
    root = _storage_root()
    relative = relative_parent / (uuid4().hex + image.extension)
    destination = (root / relative).resolve()
    if not destination.is_relative_to(root):
        raise RuntimeError("Görsel depolama yolu güvenli kökün dışında.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(destination.name + "." + uuid4().hex + ".tmp")
    try:
        with temp.open("xb") as handle:
            handle.write(image.content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, destination)
    finally:
        if temp.exists():
            temp.unlink()
    return relative.as_posix()


def store_product_image(
    image: PreparedImage,
    *,
    business_id: UUID,
    product_id: UUID,
) -> str:
    return _store_image(image, Path(str(business_id)) / str(product_id))


def store_request_image(
    image: PreparedImage,
    *,
    business_id: UUID,
    request_id: UUID,
) -> str:
    return _store_image(
        image,
        Path(str(business_id)) / "service-requests" / str(request_id),
    )


def stored_image_path(storage_locator: str) -> Path:
    root = _storage_root()
    candidate = (root / Path(storage_locator)).resolve()
    if not candidate.is_relative_to(root):
        raise FileNotFoundError("Görsel yolu geçersiz.")
    if not candidate.is_file():
        raise FileNotFoundError("Görsel dosyası bulunamadı.")
    return candidate


def delete_stored_image(storage_locator: str) -> None:
    try:
        path = stored_image_path(storage_locator)
    except FileNotFoundError:
        return
    path.unlink()


def _provider_signature(
    image_version_id: UUID,
    expires: int,
    content_sha256: str,
    purpose: str,
) -> str:
    message = (
        f"provider-image-v1:{purpose}:{image_version_id}:{expires}:{content_sha256}"
    ).encode()
    return hmac.new(
        IDENTITY_HMAC_KEY.encode("utf-8"), message, "sha256"
    ).hexdigest()


def _provider_image_url(
    image_version: StoredImageVersion,
    endpoint: str,
    *,
    purpose: str,
) -> str:
    if not image_version.content_sha256:
        raise ValueError("Sağlayıcı bağlantısı için görsel özeti bulunamadı.")
    expires = int(time.time()) + PROVIDER_IMAGE_URL_TTL_SECONDS
    query = urlencode(
        {
            "expires": expires,
            "signature": _provider_signature(
                image_version.id,
                expires,
                image_version.content_sha256,
                purpose,
            ),
        }
    )
    return (
        f"{PUBLIC_API_URL}{endpoint}/{image_version.id}?{query}"
    )


def provider_image_url(image_version: StoredImageVersion) -> str:
    return _provider_image_url(
        image_version,
        "/api/v1/provider-images",
        purpose="product",
    )


def provider_request_image_url(image_version: StoredImageVersion) -> str:
    return _provider_image_url(
        image_version,
        "/api/v1/provider-request-images",
        purpose="service_request",
    )


def provider_signature_is_valid(
    image_version: StoredImageVersion,
    *,
    expires: int,
    signature: str,
    purpose: str = "product",
    now: int | None = None,
) -> bool:
    if not image_version.content_sha256:
        return False
    current = int(time.time()) if now is None else now
    if expires < current or expires > current + PROVIDER_IMAGE_URL_TTL_SECONDS + 5:
        return False
    expected = _provider_signature(
        image_version.id,
        expires,
        image_version.content_sha256,
        purpose,
    )
    return hmac.compare_digest(expected, signature)
