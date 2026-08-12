"""Environment-driven backend configuration.

Configuration is loaded once when the process starts.  The explicit validation
function is intentionally separate so the application can fail before touching
the database or accepting traffic.
"""

from __future__ import annotations

import os
from ipaddress import ip_network
from math import isfinite
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit


def _csv_env(name: str, default: str = "") -> frozenset[str]:
    return frozenset(
        item.strip().lower().rstrip(".")
        for item in os.getenv(name, default).split(",")
        if item.strip()
    )


def _origin_csv_env(name: str, default: str = "") -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(
            item.strip().rstrip("/")
            for item in os.getenv(name, default).split(",")
            if item.strip()
        )
    )


def _bool_env(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_DATABASE_URL = (
    "sqlite:///" + (BACKEND_ROOT / "esnafos.db").as_posix()
)
# A missing development key gets a process-local random value instead of a
# forgeable repository-wide secret. Production still requires an explicit key.
DEFAULT_JWT_SECRET_KEY = token_urlsafe(48)
DEFAULT_IDENTITY_HMAC_KEY = (
    "development-only-stable-identity-key-change-before-deployment"
)
_SECRET_PLACEHOLDERS = frozenset(
    {
        "change-me",
        "changeme",
        "replace-me",
        "replace-with-a-long-random-secret",
        "replace-with-a-long-random-identity-key",
        DEFAULT_JWT_SECRET_KEY.lower(),
        DEFAULT_IDENTITY_HMAC_KEY.lower(),
    }
)

APP_ENVIRONMENT = os.getenv("ESNAFOS_APP_ENVIRONMENT", "development").strip().lower()
DATABASE_URL = os.getenv("ESNAFOS_DATABASE_URL", DEFAULT_SQLITE_DATABASE_URL).strip()
JWT_SECRET_KEY = os.getenv("ESNAFOS_JWT_SECRET_KEY", DEFAULT_JWT_SECRET_KEY)
IDENTITY_HMAC_KEY = os.getenv(
    "ESNAFOS_IDENTITY_HMAC_KEY", DEFAULT_IDENTITY_HMAC_KEY
)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ESNAFOS_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)
CORS_ALLOWED_ORIGINS = _origin_csv_env(
    "ESNAFOS_CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:8081,http://127.0.0.1:8081",
)
PUBLIC_WEB_URL = os.getenv(
    "ESNAFOS_PUBLIC_WEB_URL", "http://localhost:8081"
).strip().rstrip("/")
PUBLIC_API_URL = os.getenv(
    "ESNAFOS_PUBLIC_API_URL", "http://127.0.0.1:8000"
).strip().rstrip("/")
PUBLIC_COUPON_VIEW_WINDOW_MINUTES = int(
    os.getenv("ESNAFOS_PUBLIC_COUPON_VIEW_WINDOW_MINUTES", "30")
)
PUBLIC_COUPON_VIEW_SOURCE_LIMIT = int(
    os.getenv("ESNAFOS_PUBLIC_COUPON_VIEW_SOURCE_LIMIT", "100")
)
MAX_REQUEST_BODY_BYTES = int(
    os.getenv("ESNAFOS_MAX_REQUEST_BODY_BYTES", "262144")
)
MAX_IMAGE_UPLOAD_BYTES = int(
    os.getenv("ESNAFOS_MAX_IMAGE_UPLOAD_BYTES", str(8 * 1024 * 1024))
)
MAX_IMAGE_UPLOAD_REQUEST_BYTES = int(
    os.getenv(
        "ESNAFOS_MAX_IMAGE_UPLOAD_REQUEST_BYTES",
        str(MAX_IMAGE_UPLOAD_BYTES + 1024 * 1024),
    )
)
MAX_IMAGE_PIXELS = int(os.getenv("ESNAFOS_MAX_IMAGE_PIXELS", "20000000"))
MIN_IMAGE_WIDTH = int(os.getenv("ESNAFOS_MIN_IMAGE_WIDTH", "64"))
MIN_IMAGE_HEIGHT = int(os.getenv("ESNAFOS_MIN_IMAGE_HEIGHT", "64"))
TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH = int(
    os.getenv("ESNAFOS_TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH", "640")
)
TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT = int(
    os.getenv("ESNAFOS_TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT", "480")
)
TEKLIFOS_RECOMMENDED_IMAGE_WIDTH = int(
    os.getenv("ESNAFOS_TEKLIFOS_RECOMMENDED_IMAGE_WIDTH", "1280")
)
TEKLIFOS_RECOMMENDED_IMAGE_HEIGHT = int(
    os.getenv("ESNAFOS_TEKLIFOS_RECOMMENDED_IMAGE_HEIGHT", "960")
)
TEKLIFOS_IMAGE_QUALITY_THRESHOLD = float(
    os.getenv("ESNAFOS_TEKLIFOS_IMAGE_QUALITY_THRESHOLD", "60")
)
TEKLIFOS_IMAGE_LIGHT_THRESHOLD = float(
    os.getenv("ESNAFOS_TEKLIFOS_IMAGE_LIGHT_THRESHOLD", "35")
)
TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD = float(
    os.getenv("ESNAFOS_TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD", "35")
)
MAX_IMAGE_ASPECT_RATIO = float(
    os.getenv("ESNAFOS_MAX_IMAGE_ASPECT_RATIO", "10")
)
_PRODUCT_IMAGE_STORAGE_ROOT_VALUE = Path(
    os.getenv(
        "ESNAFOS_PRODUCT_IMAGE_STORAGE_ROOT",
        str(BACKEND_ROOT / ".esnafos-data" / "product-images"),
    )
).expanduser()
PRODUCT_IMAGE_STORAGE_ROOT = (
    _PRODUCT_IMAGE_STORAGE_ROOT_VALUE
    if _PRODUCT_IMAGE_STORAGE_ROOT_VALUE.is_absolute()
    else BACKEND_ROOT / _PRODUCT_IMAGE_STORAGE_ROOT_VALUE
)
PROVIDER_IMAGE_URL_TTL_SECONDS = int(
    os.getenv("ESNAFOS_PROVIDER_IMAGE_URL_TTL_SECONDS", "300")
)

VERIFICATION_DELIVERY_MODE = os.getenv(
    "ESNAFOS_VERIFICATION_DELIVERY_MODE", "development"
).strip().lower()
VERIFICATION_REQUESTS_PER_HOUR = int(
    os.getenv("ESNAFOS_VERIFICATION_REQUESTS_PER_HOUR", "3")
)
VERIFICATION_MAX_ATTEMPTS = int(
    os.getenv("ESNAFOS_VERIFICATION_MAX_ATTEMPTS", "5")
)
PENDING_ACCOUNT_EXPIRY_HOURS = int(
    os.getenv("ESNAFOS_PENDING_ACCOUNT_EXPIRY_HOURS", "24")
)

# Verification delivery: local responses expose the secret only in development.
SMTP_HOST = os.getenv("ESNAFOS_SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("ESNAFOS_SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("ESNAFOS_SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("ESNAFOS_SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("ESNAFOS_SMTP_FROM_EMAIL", "").strip()
SMTP_SECURITY = os.getenv("ESNAFOS_SMTP_SECURITY", "starttls").strip().lower()
EMAIL_VERIFICATION_URL = os.getenv(
    "ESNAFOS_EMAIL_VERIFICATION_URL", f"{PUBLIC_WEB_URL}/verify-email"
).strip()
NETGSM_USERCODE = os.getenv("ESNAFOS_NETGSM_USERCODE", "").strip()
NETGSM_PASSWORD = os.getenv("ESNAFOS_NETGSM_PASSWORD", "")
NETGSM_HEADER = os.getenv("ESNAFOS_NETGSM_HEADER", "").strip()
PROVIDER_TIMEOUT_SECONDS = float(
    os.getenv("ESNAFOS_PROVIDER_TIMEOUT_SECONDS", "10")
)

# Optional ML/CV services. Disabled mode is an explicit, safe preview-only
# configuration; providers mode calls the two operator-configured endpoints.
ANALYSIS_MODE = os.getenv("ESNAFOS_ANALYSIS_MODE", "disabled").strip().lower()
ANALYSIS_TIMEOUT_SECONDS = float(
    os.getenv("ESNAFOS_ANALYSIS_TIMEOUT_SECONDS", "10")
)
ANALYSIS_MAX_RESPONSE_BYTES = int(
    os.getenv("ESNAFOS_ANALYSIS_MAX_RESPONSE_BYTES", "65536")
)
IMAGE_CHANGES_PER_CREDIT = int(
    os.getenv("ESNAFOS_IMAGE_CHANGES_PER_CREDIT", "3")
)
IMAGE_ANALYSIS_QUOTA_ENFORCED = _bool_env(
    "ESNAFOS_IMAGE_ANALYSIS_QUOTA_ENFORCED", "false"
)
CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA = _bool_env(
    "ESNAFOS_CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA", "false"
)
ML_SERVICE_URL = os.getenv("ESNAFOS_ML_SERVICE_URL", "").strip()
ML_SERVICE_TOKEN = os.getenv("ESNAFOS_ML_SERVICE_TOKEN", "")
CV_SERVICE_URL = os.getenv("ESNAFOS_CV_SERVICE_URL", "").strip()
CV_SERVICE_TOKEN = os.getenv("ESNAFOS_CV_SERVICE_TOKEN", "")

# Registration abuse controls. Device IDs are supporting signals, not identity.
CAPTCHA_MODE = os.getenv("ESNAFOS_CAPTCHA_MODE", "development").strip().lower()
TURNSTILE_SECRET_KEY = os.getenv("ESNAFOS_TURNSTILE_SECRET_KEY", "")
TURNSTILE_EXPECTED_HOSTNAMES = _csv_env("ESNAFOS_TURNSTILE_EXPECTED_HOSTNAMES")
TURNSTILE_EXPECTED_ACTION = os.getenv(
    "ESNAFOS_TURNSTILE_EXPECTED_ACTION", "register"
).strip()
REGISTRATION_IP_CAPTCHA_THRESHOLD = int(
    os.getenv("ESNAFOS_REGISTRATION_IP_CAPTCHA_THRESHOLD", "3")
)
REGISTRATION_IP_HARD_LIMIT = int(
    os.getenv("ESNAFOS_REGISTRATION_IP_HARD_LIMIT", "10")
)
REGISTRATION_DEVICE_CAPTCHA_THRESHOLD = int(
    os.getenv("ESNAFOS_REGISTRATION_DEVICE_CAPTCHA_THRESHOLD", "2")
)
REGISTRATION_DEVICE_HARD_LIMIT = int(
    os.getenv("ESNAFOS_REGISTRATION_DEVICE_HARD_LIMIT", "3")
)
TRUST_PROXY_HEADERS = _bool_env("ESNAFOS_TRUST_PROXY_HEADERS")
TRUSTED_PROXY_IPS = _csv_env("ESNAFOS_TRUSTED_PROXY_IPS")
DISPOSABLE_EMAIL_DOMAINS = _csv_env(
    "ESNAFOS_DISPOSABLE_EMAIL_DOMAINS",
    "10minutemail.com,guerrillamail.com,mailinator.com,tempmail.com",
)

# Login failures are audited with HMAC-pseudonymized IP/e-mail signals.
LOGIN_RATE_LIMIT_WINDOW_MINUTES = int(
    os.getenv("ESNAFOS_LOGIN_RATE_LIMIT_WINDOW_MINUTES", "15")
)
LOGIN_IP_HARD_LIMIT = int(os.getenv("ESNAFOS_LOGIN_IP_HARD_LIMIT", "30"))
LOGIN_ACCOUNT_HARD_LIMIT = int(
    os.getenv("ESNAFOS_LOGIN_ACCOUNT_HARD_LIMIT", "5")
)


def _valid_service_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme.lower() in {"http", "https"}
        and bool(parsed.hostname)
        and (port is None or 1 <= port <= 65535)
        and parsed.username is None
        and parsed.password is None
        and not parsed.fragment
    )


def _valid_public_origin(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme.lower() in {"http", "https"}
        and bool(parsed.hostname)
        and (port is None or 1 <= port <= 65535)
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )


def configuration_errors() -> tuple[str, ...]:
    """Return all unsafe or internally inconsistent runtime settings."""

    errors: list[str] = []
    normalized_jwt_secret = JWT_SECRET_KEY.strip()
    normalized_identity_key = IDENTITY_HMAC_KEY.strip()
    if APP_ENVIRONMENT not in {"development", "test", "production"}:
        errors.append("ESNAFOS_APP_ENVIRONMENT development, test veya production olmalıdır.")
    if not DATABASE_URL:
        errors.append("ESNAFOS_DATABASE_URL boş olamaz.")
    if not _valid_public_origin(PUBLIC_WEB_URL):
        errors.append(
            "ESNAFOS_PUBLIC_WEB_URL yalnız geçerli bir HTTP(S) origin olmalıdır."
        )
    if not _valid_public_origin(PUBLIC_API_URL):
        errors.append(
            "ESNAFOS_PUBLIC_API_URL yalnız geçerli bir HTTP(S) origin olmalıdır."
        )
    if PUBLIC_COUPON_VIEW_WINDOW_MINUTES <= 0:
        errors.append("ESNAFOS_PUBLIC_COUPON_VIEW_WINDOW_MINUTES pozitif olmalıdır.")
    if PUBLIC_COUPON_VIEW_SOURCE_LIMIT <= 0:
        errors.append("ESNAFOS_PUBLIC_COUPON_VIEW_SOURCE_LIMIT pozitif olmalıdır.")
    if MAX_REQUEST_BODY_BYTES <= 0:
        errors.append("ESNAFOS_MAX_REQUEST_BODY_BYTES pozitif olmalıdır.")
    if MAX_IMAGE_UPLOAD_BYTES <= 0:
        errors.append("ESNAFOS_MAX_IMAGE_UPLOAD_BYTES pozitif olmalıdır.")
    if MAX_IMAGE_UPLOAD_REQUEST_BYTES <= MAX_IMAGE_UPLOAD_BYTES:
        errors.append(
            "ESNAFOS_MAX_IMAGE_UPLOAD_REQUEST_BYTES dosya sınırından büyük olmalıdır."
        )
    if MAX_IMAGE_PIXELS <= 0:
        errors.append("ESNAFOS_MAX_IMAGE_PIXELS pozitif olmalıdır.")
    if MIN_IMAGE_WIDTH <= 0 or MIN_IMAGE_HEIGHT <= 0:
        errors.append(
            "ESNAFOS_MIN_IMAGE_WIDTH ve ESNAFOS_MIN_IMAGE_HEIGHT pozitif olmalıdır."
        )
    if (
        TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH <= 0
        or TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT <= 0
        or TEKLIFOS_RECOMMENDED_IMAGE_WIDTH < TEKLIFOS_MIN_REQUEST_IMAGE_WIDTH
        or TEKLIFOS_RECOMMENDED_IMAGE_HEIGHT < TEKLIFOS_MIN_REQUEST_IMAGE_HEIGHT
    ):
        errors.append(
            "TEKLİFOS görsel çözünürlük sınırları pozitif ve tutarlı olmalıdır."
        )
    for name, value in (
        ("ESNAFOS_TEKLIFOS_IMAGE_QUALITY_THRESHOLD", TEKLIFOS_IMAGE_QUALITY_THRESHOLD),
        ("ESNAFOS_TEKLIFOS_IMAGE_LIGHT_THRESHOLD", TEKLIFOS_IMAGE_LIGHT_THRESHOLD),
        (
            "ESNAFOS_TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD",
            TEKLIFOS_IMAGE_SHARPNESS_THRESHOLD,
        ),
    ):
        if not isfinite(value) or not 0 <= value <= 100:
            errors.append(f"{name} 0-100 arasında ve sonlu olmalıdır.")
    if (
        not isfinite(MAX_IMAGE_ASPECT_RATIO)
        or MAX_IMAGE_ASPECT_RATIO < 1
    ):
        errors.append(
            "ESNAFOS_MAX_IMAGE_ASPECT_RATIO en az 1 ve sonlu olmalıdır."
        )
    if not 30 <= PROVIDER_IMAGE_URL_TTL_SECONDS <= 900:
        errors.append(
            "ESNAFOS_PROVIDER_IMAGE_URL_TTL_SECONDS 30-900 arasında olmalıdır."
        )
    if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
        errors.append("ESNAFOS_ACCESS_TOKEN_EXPIRE_MINUTES pozitif olmalıdır.")
    if VERIFICATION_REQUESTS_PER_HOUR <= 0:
        errors.append("ESNAFOS_VERIFICATION_REQUESTS_PER_HOUR pozitif olmalıdır.")
    if VERIFICATION_MAX_ATTEMPTS <= 0:
        errors.append("ESNAFOS_VERIFICATION_MAX_ATTEMPTS pozitif olmalıdır.")
    if PENDING_ACCOUNT_EXPIRY_HOURS <= 0:
        errors.append("ESNAFOS_PENDING_ACCOUNT_EXPIRY_HOURS pozitif olmalıdır.")
    if not isfinite(PROVIDER_TIMEOUT_SECONDS) or PROVIDER_TIMEOUT_SECONDS <= 0:
        errors.append("ESNAFOS_PROVIDER_TIMEOUT_SECONDS pozitif olmalıdır.")
    if ANALYSIS_MODE not in {"disabled", "cv_only", "providers"}:
        errors.append(
            "ESNAFOS_ANALYSIS_MODE disabled, cv_only veya providers olmalıdır."
        )
    if not isfinite(ANALYSIS_TIMEOUT_SECONDS) or ANALYSIS_TIMEOUT_SECONDS <= 0:
        errors.append("ESNAFOS_ANALYSIS_TIMEOUT_SECONDS pozitif olmalıdır.")
    if ANALYSIS_MAX_RESPONSE_BYTES <= 0:
        errors.append("ESNAFOS_ANALYSIS_MAX_RESPONSE_BYTES pozitif olmalıdır.")
    if IMAGE_CHANGES_PER_CREDIT <= 0:
        errors.append("ESNAFOS_IMAGE_CHANGES_PER_CREDIT pozitif olmalıdır.")
    if (
        ANALYSIS_MODE in {"cv_only", "providers"}
        and not _valid_service_url(CV_SERVICE_URL)
    ):
        errors.append("ESNAFOS_CV_SERVICE_URL geçerli bir HTTP(S) adresi olmalıdır.")
    if ANALYSIS_MODE == "providers" and not _valid_service_url(ML_SERVICE_URL):
        errors.append("ESNAFOS_ML_SERVICE_URL geçerli bir HTTP(S) adresi olmalıdır.")
    if not 1 <= SMTP_PORT <= 65535:
        errors.append("ESNAFOS_SMTP_PORT 1-65535 arasında olmalıdır.")
    if SMTP_SECURITY not in {"starttls", "ssl", "none"}:
        errors.append("ESNAFOS_SMTP_SECURITY starttls, ssl veya none olmalıdır.")
    if VERIFICATION_DELIVERY_MODE not in {"development", "providers"}:
        errors.append("ESNAFOS_VERIFICATION_DELIVERY_MODE development veya providers olmalıdır.")
    if CAPTCHA_MODE not in {"development", "risk", "always"}:
        errors.append("ESNAFOS_CAPTCHA_MODE development, risk veya always olmalıdır.")
    if TRUST_PROXY_HEADERS and not TRUSTED_PROXY_IPS:
        errors.append(
            "Proxy başlıkları açıldığında ESNAFOS_TRUSTED_PROXY_IPS zorunludur."
        )
    for trusted_proxy in TRUSTED_PROXY_IPS:
        try:
            ip_network(trusted_proxy, strict=False)
        except ValueError:
            errors.append(
                f"ESNAFOS_TRUSTED_PROXY_IPS geçersiz IP/CIDR içeriyor: {trusted_proxy}"
            )

    threshold_pairs = (
        (
            "ESNAFOS_REGISTRATION_IP_CAPTCHA_THRESHOLD",
            REGISTRATION_IP_CAPTCHA_THRESHOLD,
            "ESNAFOS_REGISTRATION_IP_HARD_LIMIT",
            REGISTRATION_IP_HARD_LIMIT,
        ),
        (
            "ESNAFOS_REGISTRATION_DEVICE_CAPTCHA_THRESHOLD",
            REGISTRATION_DEVICE_CAPTCHA_THRESHOLD,
            "ESNAFOS_REGISTRATION_DEVICE_HARD_LIMIT",
            REGISTRATION_DEVICE_HARD_LIMIT,
        ),
    )
    for threshold_name, threshold, limit_name, hard_limit in threshold_pairs:
        if threshold < 0:
            errors.append(f"{threshold_name} negatif olamaz.")
        if hard_limit <= threshold:
            errors.append(
                f"{limit_name}, CAPTCHA tekrarına izin vermek için {threshold_name} "
                "değerinden büyük olmalıdır."
            )
    if LOGIN_RATE_LIMIT_WINDOW_MINUTES <= 0:
        errors.append("ESNAFOS_LOGIN_RATE_LIMIT_WINDOW_MINUTES pozitif olmalıdır.")
    if LOGIN_IP_HARD_LIMIT <= 0 or LOGIN_ACCOUNT_HARD_LIMIT <= 0:
        errors.append("Giriş denemesi sınırları pozitif olmalıdır.")

    if APP_ENVIRONMENT == "production":
        if (
            normalized_jwt_secret.lower() in _SECRET_PLACEHOLDERS
            or len(normalized_jwt_secret) < 32
        ):
            errors.append(
                "Production ortamında en az 32 karakterlik özel bir "
                "ESNAFOS_JWT_SECRET_KEY zorunludur."
            )
        if (
            normalized_identity_key.lower() in _SECRET_PLACEHOLDERS
            or len(normalized_identity_key) < 32
        ):
            errors.append(
                "Production ortamında en az 32 karakterlik kalıcı ve özel bir "
                "ESNAFOS_IDENTITY_HMAC_KEY zorunludur."
            )
        if normalized_identity_key == normalized_jwt_secret:
            errors.append(
                "ESNAFOS_IDENTITY_HMAC_KEY, ESNAFOS_JWT_SECRET_KEY değerinden "
                "farklı olmalıdır."
            )
        if not DATABASE_URL.lower().startswith("postgresql+psycopg://"):
            errors.append(
                "Production ortamında ESNAFOS_DATABASE_URL, "
                "postgresql+psycopg:// ile başlayan bir PostgreSQL bağlantısı olmalıdır."
            )
        if VERIFICATION_DELIVERY_MODE != "providers":
            errors.append(
                "Production ortamında ESNAFOS_VERIFICATION_DELIVERY_MODE=providers olmalıdır."
            )
        if not all((SMTP_HOST, SMTP_FROM_EMAIL)):
            errors.append("Production ortamında SMTP sunucusu ve gönderen adresi zorunludur.")
        if SMTP_USERNAME and not SMTP_PASSWORD:
            errors.append("SMTP kullanıcı adı verildiğinde parola da zorunludur.")
        if SMTP_SECURITY == "none":
            errors.append("Production ortamında şifresiz SMTP kullanılamaz.")
        if not all((NETGSM_USERCODE, NETGSM_PASSWORD, NETGSM_HEADER)):
            errors.append("Production ortamında Netgsm OTP bilgileri zorunludur.")
        if not EMAIL_VERIFICATION_URL.lower().startswith("https://"):
            errors.append("Production e-posta doğrulama adresi HTTPS olmalıdır.")
        if CAPTCHA_MODE not in {"risk", "always"}:
            errors.append("Production ortamında gerçek Turnstile doğrulaması zorunludur.")
        if not TURNSTILE_SECRET_KEY:
            errors.append("Production ortamında Turnstile gizli anahtarı zorunludur.")
        if not TURNSTILE_EXPECTED_HOSTNAMES:
            errors.append("Production ortamında Turnstile alan adı allowlist'i zorunludur.")
        if not TURNSTILE_EXPECTED_ACTION:
            errors.append("Production ortamında Turnstile action değeri zorunludur.")
        if not CORS_ALLOWED_ORIGINS or "*" in CORS_ALLOWED_ORIGINS:
            errors.append("Production CORS origin listesi açık ve sınırlı olmalıdır.")
        if not PUBLIC_WEB_URL.startswith("https://") or not PUBLIC_API_URL.startswith("https://"):
            errors.append("Production public web ve API adresleri HTTPS olmalıdır.")
        if ANALYSIS_MODE in {"cv_only", "providers"}:
            if not CV_SERVICE_URL.lower().startswith("https://"):
                errors.append("Production CV servis adresi HTTPS olmalıdır.")
            if not CV_SERVICE_TOKEN.strip():
                errors.append(
                    "Production CV servisi için erişim anahtarı zorunludur."
                )
        if ANALYSIS_MODE == "providers":
            if not ML_SERVICE_URL.lower().startswith("https://"):
                errors.append("Production ML servis adresi HTTPS olmalıdır.")
            if not ML_SERVICE_TOKEN.strip():
                errors.append(
                    "Production ML servisi için ayrı erişim anahtarı zorunludur."
                )

    return tuple(errors)


def validate_runtime_configuration() -> None:
    """Fail closed when startup settings would weaken authentication."""

    errors = configuration_errors()
    if errors:
        raise RuntimeError("Geçersiz EsnafOS yapılandırması:\n- " + "\n- ".join(errors))
