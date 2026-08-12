"""Verification delivery adapters for local development, SMTP, and Netgsm OTP."""

from __future__ import annotations

import base64
import json
import re
import smtplib
import ssl
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import HTTPException

from .config import (
    APP_ENVIRONMENT,
    EMAIL_VERIFICATION_URL,
    NETGSM_HEADER,
    NETGSM_PASSWORD,
    NETGSM_USERCODE,
    PROVIDER_TIMEOUT_SECONDS,
    SMTP_FROM_EMAIL,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_SECURITY,
    SMTP_USERNAME,
    VERIFICATION_DELIVERY_MODE,
)

NETGSM_OTP_URL = "https://api.netgsm.com.tr/sms/rest/v2/otp"


def _provider_unavailable(message: str) -> HTTPException:
    return HTTPException(status_code=503, detail=message)


def _provider_failed(message: str) -> HTTPException:
    return HTTPException(status_code=502, detail=message)


def _send_email(destination: str, secret: str) -> None:
    if not SMTP_HOST or not SMTP_FROM_EMAIL:
        raise _provider_unavailable("SMTP e-posta ayarları eksik.")
    if SMTP_SECURITY not in {"starttls", "ssl", "none"}:
        raise _provider_unavailable("ESNAFOS_SMTP_SECURITY geçersiz.")

    verify_url = f"{EMAIL_VERIFICATION_URL}?{urlencode({'token': secret})}"
    message = EmailMessage()
    message["Subject"] = "EsnafOS AI e-posta doğrulaması"
    message["From"] = SMTP_FROM_EMAIL
    message["To"] = destination
    message.set_content(
        "EsnafOS AI hesabınızı doğrulamak için aşağıdaki bağlantıyı açın.\n\n"
        f"{verify_url}\n\nBu bağlantı 30 dakika geçerlidir."
    )

    context = ssl.create_default_context()
    try:
        if SMTP_SECURITY == "ssl":
            client: smtplib.SMTP = smtplib.SMTP_SSL(
                SMTP_HOST, SMTP_PORT, timeout=PROVIDER_TIMEOUT_SECONDS, context=context
            )
        else:
            client = smtplib.SMTP(
                SMTP_HOST, SMTP_PORT, timeout=PROVIDER_TIMEOUT_SECONDS
            )
        with client:
            if SMTP_SECURITY == "starttls":
                client.starttls(context=context)
            if SMTP_USERNAME:
                client.login(SMTP_USERNAME, SMTP_PASSWORD)
            client.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise _provider_failed("Doğrulama e-postası gönderilemedi.") from exc


def _netgsm_number(phone_number: str) -> str:
    # Netgsm's domestic OTP route is intentionally limited to Turkish mobile
    # MSISDNs.  Landlines such as +90312... must never reach the provider.
    if re.fullmatch(r"\+905\d{9}", phone_number):
        return phone_number[3:]
    raise HTTPException(
        status_code=422,
        detail="Netgsm OTP için +905XXXXXXXXX biçiminde Türkiye mobil numarası gerekli.",
    )


def validate_phone_destination(phone_number: str) -> None:
    """Fail before account creation when the configured provider cannot deliver."""

    if VERIFICATION_DELIVERY_MODE == "providers":
        _netgsm_number(phone_number)


def _send_netgsm_otp(destination: str, secret: str) -> None:
    if not NETGSM_USERCODE or not NETGSM_PASSWORD or not NETGSM_HEADER:
        raise _provider_unavailable("Netgsm OTP ayarları eksik.")

    credentials = base64.b64encode(
        f"{NETGSM_USERCODE}:{NETGSM_PASSWORD}".encode()
    ).decode("ascii")
    payload = json.dumps(
        {
            "msgheader": NETGSM_HEADER,
            "msg": f"EsnafOS AI dogrulama kodunuz: {secret}",
            "no": _netgsm_number(destination),
        }
    ).encode("utf-8")
    request = Request(
        NETGSM_OTP_URL,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        # The Request URL is the fixed HTTPS Netgsm constant, never client input.
        with urlopen(request, timeout=PROVIDER_TIMEOUT_SECONDS) as response:  # nosec B310
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise _provider_failed("Telefon doğrulama kodu gönderilemedi.") from exc
    if not isinstance(result, dict) or str(result.get("code")) != "00":
        raise _provider_failed("Netgsm OTP isteğini kabul etmedi.")


def deliver_verification(channel: str, destination: str, secret: str) -> str | None:
    """Deliver a secret and return it only when explicitly running locally."""

    if VERIFICATION_DELIVERY_MODE == "development":
        if APP_ENVIRONMENT == "production":
            raise _provider_unavailable(
                "Production ortamında geliştirme doğrulama teslimatı kapalıdır."
            )
        return secret
    if VERIFICATION_DELIVERY_MODE != "providers":
        raise _provider_unavailable("Doğrulama teslimat modu geçersiz.")
    if channel == "email":
        _send_email(destination, secret)
    elif channel == "phone":
        _send_netgsm_otp(destination, secret)
    else:
        raise ValueError(f"Unsupported verification channel: {channel}")
    return None
