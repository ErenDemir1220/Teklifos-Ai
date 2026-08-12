"""Bounded and allowlisted image retrieval for backend-signed URLs."""

from __future__ import annotations

import warnings
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError

from .config import (
    DEFAULT_IMAGE_PATH_PREFIX,
    Settings,
    canonical_origin,
    normalize_hostname,
)

SUPPORTED_CONTENT_TYPES = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)
TRANSPARENT_BACKGROUND_COLOR = (255, 255, 255)


class ImageFetchError(RuntimeError):
    """Raised when a provider image cannot be retrieved or validated."""


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_image_url(
    image_url: str,
    allowed_hosts: tuple[str, ...],
    *,
    allowed_origins: tuple[str, ...] = (),
    allowed_path_prefixes: tuple[str, ...] = (
        DEFAULT_IMAGE_PATH_PREFIX,
    ),
) -> None:
    try:
        parsed = urlsplit(image_url)
        raw_hostname = parsed.hostname or ""
    except ValueError as exc:
        raise ImageFetchError("Görsel adresi geçersiz.") from exc
    if parsed.scheme not in {"http", "https"}:
        raise ImageFetchError("Görsel adresi HTTP veya HTTPS olmalıdır.")
    if parsed.username or parsed.password:
        raise ImageFetchError("Görsel adresi kullanıcı bilgisi içeremez.")
    if parsed.fragment:
        raise ImageFetchError("Görsel adresi fragment içeremez.")
    hostname = normalize_hostname(raw_hostname)
    if hostname is None:
        raise ImageFetchError("Görsel adresinin sunucusu geçersiz.")
    if allowed_origins:
        request_origin = canonical_origin(
            f"{parsed.scheme}://{parsed.netloc}"
        )
        configured_origins = {
            origin
            for item in allowed_origins
            if (origin := canonical_origin(item)) is not None
        }
        if request_origin is None or request_origin not in configured_origins:
            raise ImageFetchError("Görsel adresinin origin bilgisine erişim izni yok.")
    else:
        configured_hosts = {
            normalized
            for item in allowed_hosts
            if (normalized := normalize_hostname(item)) is not None
        }
        if hostname not in configured_hosts:
            raise ImageFetchError("Görsel adresinin sunucusuna erişim izni yok.")

    decoded_path = unquote(parsed.path)
    if (
        not decoded_path
        or "\\" in decoded_path
        or "\x00" in decoded_path
        or any(segment in {".", ".."} for segment in decoded_path.split("/"))
        or not any(
            decoded_path.startswith(prefix)
            for prefix in allowed_path_prefixes
        )
    ):
        raise ImageFetchError("Görsel adresinin yoluna erişim izni yok.")


def _read_bounded(response, max_bytes: int) -> bytes:
    content_length = response.headers.get("Content-Length")
    if content_length:
        try:
            parsed_length = int(content_length)
            if parsed_length < 0:
                raise ValueError
            if parsed_length > max_bytes:
                raise ImageFetchError("Görsel izin verilen dosya boyutunu aşıyor.")
        except ValueError as exc:
            raise ImageFetchError("Görsel boyut başlığı geçersiz.") from exc

    payload = response.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ImageFetchError("Görsel izin verilen dosya boyutunu aşıyor.")
    return payload


def decode_image(
    payload: bytes,
    max_pixels: int,
    *,
    min_width: int = 64,
    min_height: int = 64,
    max_aspect_ratio: float = 10.0,
) -> Image.Image:
    if not payload:
        raise ImageFetchError("Görsel yanıtı boş.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(payload)) as source:
                width, height = source.size
                if width * height > max_pixels:
                    raise ImageFetchError("Görsel izin verilen piksel sınırını aşıyor.")
                if width < min_width or height < min_height:
                    raise ImageFetchError(
                        "Görsel minimum çözünürlük sınırının altında."
                    )
                aspect_ratio = max(width / height, height / width)
                if aspect_ratio > max_aspect_ratio:
                    raise ImageFetchError(
                        "Görsel en-boy oranı güvenli sınırı aşıyor."
                    )
                source.load()
                if "A" in source.getbands() or "transparency" in source.info:
                    rgba = source.convert("RGBA")
                    try:
                        background = Image.new(
                            "RGB",
                            rgba.size,
                            TRANSPARENT_BACKGROUND_COLOR,
                        )
                        background.paste(rgba, mask=rgba.getchannel("A"))
                        return background
                    finally:
                        rgba.close()
                return source.convert("RGB")
    except (
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
    ) as exc:
        raise ImageFetchError("Yanıt desteklenen ve geçerli bir görsel değil.") from exc
    except Image.DecompressionBombError as exc:
        raise ImageFetchError("Görsel izin verilen piksel sınırını aşıyor.") from exc


def load_image(image_url: str, settings: Settings) -> Image.Image:
    validate_image_url(
        image_url,
        settings.allowed_image_hosts,
        allowed_origins=settings.allowed_image_origins,
        allowed_path_prefixes=settings.allowed_image_path_prefixes,
    )
    request = Request(
        image_url,
        headers={
            "Accept": ", ".join(sorted(SUPPORTED_CONTENT_TYPES)),
            "User-Agent": "EsnafOS-CV/0.1",
        },
        method="GET",
    )
    opener = build_opener(_RejectRedirects())
    try:
        with opener.open(
            request,
            timeout=settings.image_timeout_seconds,
        ) as response:
            content_type = response.headers.get_content_type().lower()
            if content_type not in SUPPORTED_CONTENT_TYPES:
                raise ImageFetchError("Yanıt desteklenen bir görsel türü değil.")
            payload = _read_bounded(response, settings.max_image_bytes)
    except ImageFetchError:
        raise
    except HTTPError as exc:
        raise ImageFetchError(
            f"Görsel sunucusu HTTP {exc.code} hatası döndürdü."
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ImageFetchError("Görsel sunucusuna güvenli bağlantı kurulamadı.") from exc

    return decode_image(
        payload,
        settings.max_image_pixels,
        min_width=settings.min_image_width,
        min_height=settings.min_image_height,
        max_aspect_ratio=settings.max_image_aspect_ratio,
    )
