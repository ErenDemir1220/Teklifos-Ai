"""Cloudflare Turnstile server-side validation."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException

from .config import (
    APP_ENVIRONMENT,
    CAPTCHA_MODE,
    PROVIDER_TIMEOUT_SECONDS,
    TURNSTILE_EXPECTED_ACTION,
    TURNSTILE_EXPECTED_HOSTNAMES,
    TURNSTILE_SECRET_KEY,
)

TURNSTILE_SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_captcha(token: str | None, remote_ip: str, required: bool) -> None:
    if CAPTCHA_MODE == "development":
        if APP_ENVIRONMENT == "production":
            raise HTTPException(
                status_code=503,
                detail="Production ortamında geliştirme CAPTCHA modu kapalıdır.",
            )
        return
    if CAPTCHA_MODE not in {"risk", "always"}:
        raise HTTPException(status_code=503, detail="CAPTCHA modu geçersiz.")
    if CAPTCHA_MODE != "always" and not required:
        return
    if not token or not token.strip():
        raise HTTPException(
            status_code=428,
            detail={"code": "CAPTCHA_REQUIRED", "message": "Güvenlik doğrulaması gerekli."},
        )
    if not TURNSTILE_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Turnstile gizli anahtarı eksik.")

    request = Request(
        TURNSTILE_SITEVERIFY_URL,
        data=json.dumps(
            {
                "secret": TURNSTILE_SECRET_KEY,
                "response": token,
                "remoteip": remote_ip,
            }
        ).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        # The Request URL is the fixed HTTPS constant above, never client input.
        with urlopen(request, timeout=PROVIDER_TIMEOUT_SECONDS) as response:  # nosec B310
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503, detail="Güvenlik doğrulama servisine ulaşılamadı."
        ) from exc
    if not isinstance(result, dict) or result.get("success") is not True:
        raise HTTPException(status_code=400, detail="Güvenlik doğrulaması başarısız.")
    hostname_value = result.get("hostname")
    hostname = (
        hostname_value.strip().lower().rstrip(".")
        if isinstance(hostname_value, str)
        else ""
    )
    if TURNSTILE_EXPECTED_HOSTNAMES and hostname not in TURNSTILE_EXPECTED_HOSTNAMES:
        raise HTTPException(
            status_code=400,
            detail="Güvenlik doğrulaması alan adıyla eşleşmedi.",
        )
    action = result.get("action")
    if TURNSTILE_EXPECTED_ACTION and action != TURNSTILE_EXPECTED_ACTION:
        raise HTTPException(
            status_code=400,
            detail="Güvenlik doğrulaması beklenen işlemle eşleşmedi.",
        )
