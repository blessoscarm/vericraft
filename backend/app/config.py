import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))
ROOT_DIR = os.path.abspath(os.path.join(basedir, ".."))


class Config:
    """Base configuration shared by all environments."""

    # Flask
    SECRET_KEY = os.environ.get("SECRET_KEY")
    JSON_SORT_KEYS = False

    # Database
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    # JWT
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.environ.get("JWT_ACCESS_EXPIRES_MIN", 15))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.environ.get("JWT_REFRESH_EXPIRES_DAYS", 30))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    JWT_ERROR_MSG_KEY = "message"
    JWT_ACCESS_CSRF_PROTECT = False
    # Server-side token revocation (logout / refresh rotation)
    JWT_BLOCKLIST_ENABLED = True
    JWT_BLOCKLIST_TOKEN_CHECKS = ["access", "refresh"]

    # Password hashing
    BCRYPT_LOG_ROUNDS = int(os.environ.get("BCRYPT_LOG_ROUNDS", 12))

    # CORS (restrict to known frontends in production)
    CORS_ORIGINS = [
        o.strip()
        for o in os.environ.get(
            "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
        ).split(",")
        if o.strip()
    ]

    # Rate limiting
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "200 per hour")
    RATELIMIT_HEADERS = True

    # File uploads
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(ROOT_DIR, "uploads"))
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", 12)) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "mp4", "mov", "pdf"}

    # Sensitive-data field encryption (Fernet)
    FIELD_ENCRYPTION_KEY = os.environ.get("FIELD_ENCRYPTION_KEY")
    FIELD_ENCRYPTION_KEY_PREVIOUS = os.environ.get("FIELD_ENCRYPTION_KEY_PREVIOUS")
    FIELD_ENCRYPTION_KEY_VERSION = os.environ.get("FIELD_ENCRYPTION_KEY_VERSION", "1")

    # Payments (Paystack / Flutterwave)
    PAYMENT_PROVIDER = os.environ.get("PAYMENT_PROVIDER", "paystack").lower()
    PAYSTACK_SECRET_KEY = os.environ.get("PAYSTACK_SECRET_KEY", "")
    PAYSTACK_PUBLIC_KEY = os.environ.get("PAYSTACK_PUBLIC_KEY", "")
    PAYSTACK_WEBHOOK_SECRET = os.environ.get("PAYSTACK_WEBHOOK_SECRET", "")
    FLUTTERWAVE_SECRET_KEY = os.environ.get("FLUTTERWAVE_SECRET_KEY", "")
    FLUTTERWAVE_PUBLIC_KEY = os.environ.get("FLUTTERWAVE_PUBLIC_KEY", "")
    PAYMENT_SIMULATION = (
        os.environ.get("PAYMENT_SIMULATION", "true").lower() == "true"
    )

    # Frontend URL (for links in notifications)
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

    # Security headers
    USE_TALISMAN = os.environ.get("USE_TALISMAN", "false").lower() == "true"
    # When True, Talisman 301-redirects every HTTP request to HTTPS. Leave False
    # when sitting behind a TLS-terminating proxy (Render, Supabase, nginx) so their
    # HTTP health checks don't get redirected and crash-loop the service. HSTS is
    # still sent via strict_transport_security below for real browsers.
    FORCE_HTTPS = os.environ.get("FORCE_HTTPS", "false").lower() == "true"

    # Admin bootstrap + KYC
    ADMIN_REGISTRATION_CODE = os.environ.get("ADMIN_REGISTRATION_CODE")
    KYC_PROVIDER = os.environ.get("KYC_PROVIDER", "simulation").lower()
    KYC_PROVIDER_KEY = os.environ.get("KYC_PROVIDER_KEY")
    KYC_PROVIDER_APP_ID = os.environ.get("KYC_PROVIDER_APP_ID", "")

    # App metadata
    APP_NAME = "VeriCraft"
    APP_VERSION = "1.0.0"


class DevelopmentConfig(Config):
    ENV = "development"
    DEBUG = True
    # Dev-only insecure fallbacks so the app boots without secrets.
    # PRODUCTION has no fallback — keys MUST be provided via environment.
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-secret-change-me"
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or "dev-only-jwt-secret-change-me-use-at-least-32-bytes"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(ROOT_DIR, "instance", "dev.db"),
    )
    # In dev we allow self-signed/localhost CORS + permit the dev server
    CORS_ORIGINS = list(
        set(
            Config.CORS_ORIGINS
            + ["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:3000"]
        )
    )


class TestingConfig(Config):
    ENV = "testing"
    TESTING = True
    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY") or "test-secret"
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or "test-only-jwt-secret-use-at-least-32-bytes"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    # Dedicated key for automated encryption tests.
    FIELD_ENCRYPTION_KEY = (
        os.environ.get("FIELD_ENCRYPTION_KEY")
        or "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
    )
    PAYMENT_SIMULATION = True
    USE_TALISMAN = False
    # Use memory limiter for tests
    RATELIMIT_STORAGE_URI = "memory://"


class ProductionConfig(Config):
    ENV = "production"
    DEBUG = False
    USE_TALISMAN = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")

    # Production CORS: merge the explicit CORS_ORIGINS list with FRONTEND_URL so
    # the deployed SPA can call the API even if only FRONTEND_URL is configured.
    # (Without this, a Supabase-hosted frontend is blocked by the browser.)
    _origins = set(Config.CORS_ORIGINS)
    _fe = os.environ.get("FRONTEND_URL")
    if _fe:
        _origins.add(_fe.rstrip("/"))
    _co = os.environ.get("CORS_ORIGINS")
    if _co:
        _origins.update(o.strip() for o in _co.split(",") if o.strip())
    CORS_ORIGINS = sorted(_origins)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
}


def get_config(name=None):
    name = (name or os.environ.get("APP_ENV", "development")).lower()
    cfg = CONFIG_MAP.get(name, DevelopmentConfig)
    if name in ("production", "prod"):
        if not os.environ.get("DATABASE_URL"):
            raise RuntimeError("DATABASE_URL environment variable is required in production.")
        if not os.environ.get("FIELD_ENCRYPTION_KEY"):
            raise RuntimeError(
                "FIELD_ENCRYPTION_KEY is required in production "
                "(field-level encryption for NIN/BVN must be fail-closed)."
            )
    return cfg
