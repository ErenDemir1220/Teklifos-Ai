"""Environment-backed configuration for the CV service."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from ipaddress import ip_address
from math import isfinite
from urllib.parse import urlsplit


def _positive_number(name: str, default: str, cast: type[int | float]):
    raw_value = os.getenv(name, default)
    try:
        value = cast(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} sayısal bir değer olmalıdır.") from exc
    if isinstance(value, float) and not isfinite(value):
        raise ValueError(f"{name} sonlu bir değer olmalıdır.")
    if value <= 0:
        raise ValueError(f"{name} sıfırdan büyük olmalıdır.")
    return value


DEFAULT_IMAGE_PATH_PREFIX = "/api/v1/provider-images/"
_HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _csv_values(name: str, default: str = "") -> tuple[str, ...]:
    return tuple(
        item.strip()
        for item in os.getenv(name, default).split(",")
        if item.strip()
    )


def normalize_hostname(value: str) -> str | None:
    candidate = value.strip().lower().rstrip(".")
    if not candidate:
        return None
    try:
        return ip_address(candidate).compressed
    except ValueError:
        try:
            ascii_hostname = candidate.encode("idna").decode("ascii")
        except UnicodeError:
            return None
        if len(ascii_hostname) > 253:
            return None
        labels = ascii_hostname.split(".")
        if any(not _HOST_LABEL.fullmatch(label) for label in labels):
            return None
        return ascii_hostname


def canonical_origin(value: str) -> str | None:
    try:
        parsed = urlsplit(value.strip())
        raw_hostname = parsed.hostname or ""
    except ValueError:
        return None
    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    if parsed.username or parsed.password:
        return None
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        return None
    hostname = normalize_hostname(raw_hostname)
    if hostname is None:
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    port = port or (443 if parsed.scheme.lower() == "https" else 80)
    rendered_host = f"[{hostname}]" if ":" in hostname else hostname
    return f"{parsed.scheme.lower()}://{rendered_host}:{port}"


def valid_path_prefix(value: str) -> bool:
    return (
        value.startswith("/")
        and value.endswith("/")
        and "\\" not in value
        and "?" not in value
        and "#" not in value
        and all(segment not in {".", ".."} for segment in value.split("/"))
    )


@dataclass(frozen=True)
class Settings:
    bearer_token: str
    allowed_image_hosts: tuple[str, ...]
    image_timeout_seconds: float = 5.0
    max_image_bytes: int = 10 * 1024 * 1024
    max_image_pixels: int = 20_000_000
    allowed_image_origins: tuple[str, ...] = ()
    allowed_image_path_prefixes: tuple[str, ...] = (
        DEFAULT_IMAGE_PATH_PREFIX,
    )
    min_image_width: int = 64
    min_image_height: int = 64
    max_image_aspect_ratio: float = 10.0
    max_concurrent_analyses: int = 4

    @property
    def configuration_errors(self) -> tuple[str, ...]:
        errors: list[str] = []
        if len(self.bearer_token) < 32:
            errors.append("Bearer token en az 32 karakter olmalıdır.")
        normalized_hosts = tuple(
            normalize_hostname(item) for item in self.allowed_image_hosts
        )
        normalized_origins = tuple(
            canonical_origin(item) for item in self.allowed_image_origins
        )
        if not self.allowed_image_hosts and not self.allowed_image_origins:
            errors.append("En az bir görsel origin veya host izni olmalıdır.")
        if any(item is None for item in normalized_hosts):
            errors.append("Görsel host allowlist'i geçersiz değer içeriyor.")
        if any(item is None for item in normalized_origins):
            errors.append("Görsel origin allowlist'i geçersiz değer içeriyor.")
        if (
            not self.allowed_image_path_prefixes
            or any(
                not valid_path_prefix(item)
                for item in self.allowed_image_path_prefixes
            )
        ):
            errors.append("Görsel yol önekleri geçersiz.")
        numeric_checks = (
            (self.image_timeout_seconds, "Görsel zaman aşımı"),
            (self.max_image_bytes, "Görsel byte sınırı"),
            (self.max_image_pixels, "Görsel piksel sınırı"),
            (self.min_image_width, "Minimum görsel genişliği"),
            (self.min_image_height, "Minimum görsel yüksekliği"),
            (self.max_concurrent_analyses, "Eşzamanlı analiz sınırı"),
        )
        if any(
            value <= 0
            or (isinstance(value, float) and not isfinite(value))
            for value, _ in numeric_checks
        ):
            errors.extend(
                f"{label} sıfırdan büyük olmalıdır."
                for value, label in numeric_checks
                if value <= 0
                or (isinstance(value, float) and not isfinite(value))
            )
        if (
            not isfinite(self.max_image_aspect_ratio)
            or self.max_image_aspect_ratio < 1
        ):
            errors.append("Maksimum en-boy oranı en az 1 ve sonlu olmalıdır.")
        return tuple(errors)

    @property
    def is_ready(self) -> bool:
        return not self.configuration_errors

    @classmethod
    def from_env(cls) -> Settings:
        hosts = tuple(
            host.lower()
            for host in _csv_values("ESNAFOS_CV_ALLOWED_IMAGE_HOSTS")
        )
        return cls(
            bearer_token=os.getenv("ESNAFOS_CV_BEARER_TOKEN", ""),
            allowed_image_hosts=hosts,
            image_timeout_seconds=float(
                _positive_number(
                    "ESNAFOS_CV_IMAGE_TIMEOUT_SECONDS",
                    "5",
                    float,
                )
            ),
            max_image_bytes=int(
                _positive_number(
                    "ESNAFOS_CV_MAX_IMAGE_BYTES",
                    str(10 * 1024 * 1024),
                    int,
                )
            ),
            max_image_pixels=int(
                _positive_number(
                    "ESNAFOS_CV_MAX_IMAGE_PIXELS",
                    "20000000",
                    int,
                )
            ),
            allowed_image_origins=_csv_values(
                "ESNAFOS_CV_ALLOWED_IMAGE_ORIGINS"
            ),
            allowed_image_path_prefixes=_csv_values(
                "ESNAFOS_CV_ALLOWED_IMAGE_PATH_PREFIXES",
                DEFAULT_IMAGE_PATH_PREFIX,
            ),
            min_image_width=int(
                _positive_number(
                    "ESNAFOS_CV_MIN_IMAGE_WIDTH",
                    "64",
                    int,
                )
            ),
            min_image_height=int(
                _positive_number(
                    "ESNAFOS_CV_MIN_IMAGE_HEIGHT",
                    "64",
                    int,
                )
            ),
            max_image_aspect_ratio=float(
                _positive_number(
                    "ESNAFOS_CV_MAX_IMAGE_ASPECT_RATIO",
                    "10",
                    float,
                )
            ),
            max_concurrent_analyses=int(
                _positive_number(
                    "ESNAFOS_CV_MAX_CONCURRENT_ANALYSES",
                    "4",
                    int,
                )
            ),
        )
