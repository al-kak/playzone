import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name, default=False):
    return os.environ.get(name, "1" if default else "0").lower() in ("1", "true", "yes", "on")


def _int(name, default):
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _list(name):
    return [item.strip() for item in (os.environ.get(name) or "").split(",") if item.strip()]


def database_url():
    """Return a SQLAlchemy URL, normalising managed-Postgres aliases.

    Render/Heroku/Neon hand out ``postgres://`` or ``postgresql://`` URLs.
    SQLAlchemy needs an explicit driver, so point them at psycopg 3.
    """
    url = (os.environ.get("DATABASE_URL") or "sqlite:///playzone.db").strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Config:
    """Development defaults. Environment is applied in ``__init__``."""

    DEBUG = False
    TESTING = False

    SECRET_KEY = "dev-insecure-secret-change-me"
    SQLALCHEMY_DATABASE_URI = "sqlite:///playzone.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 14

    WTF_CSRF_TIME_LIMIT = None
    WTF_CSRF_SSL_STRICT = False

    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_HEADERS_ENABLED = True

    MAIL_SERVER = None
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = None
    MAIL_PASSWORD = None
    MAIL_DEFAULT_SENDER = "no-reply@playzone.local"
    MAIL_SUPPRESS_SEND = True

    SOCKETIO_ASYNC_MODE = "threading"
    SOCKETIO_CORS_ORIGINS = None

    ADMIN_EMAIL = "admin@playzone.local"
    ADMIN_PASSWORD = None

    DEFAULT_LOCALE = "en"
    SUPPORTED_LOCALES = ("en", "fr", "ar")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    COMPANY_NAME = "PLAYZONE"
    CONTACT_EMAIL = "contact@playzone.local"
    JURISDICTION = "your country"
    LEGAL_UPDATED = "2026-01-01"

    SESSION_MIN_SECONDS = 1
    SESSION_MAX_HOURS = 24

    BEHIND_PROXY = False
    PREFERRED_URL_SCHEME = "http"
    SEND_FILE_MAX_AGE_DEFAULT = 0
    TRUSTED_HOSTS = None

    def __init__(self):
        self.SECRET_KEY = os.environ.get("SECRET_KEY", self.SECRET_KEY)
        self.SQLALCHEMY_DATABASE_URI = database_url()

        self.SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
        self.REMEMBER_COOKIE_SECURE = self.SESSION_COOKIE_SECURE

        self.RATELIMIT_STORAGE_URI = os.environ.get("RATE_LIMIT_STORAGE", "memory://")

        self.MAIL_SERVER = os.environ.get("MAIL_SERVER") or None
        self.MAIL_PORT = _int("MAIL_PORT", 587)
        self.MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
        self.MAIL_USERNAME = os.environ.get("MAIL_USERNAME") or None
        self.MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD") or None
        self.MAIL_DEFAULT_SENDER = os.environ.get(
            "MAIL_DEFAULT_SENDER", "no-reply@playzone.local"
        )
        self.MAIL_SUPPRESS_SEND = not bool(self.MAIL_SERVER)
        # Never leak password-reset / verification links in API responses unless
        # explicitly enabled for local development.
        self.EXPOSE_DEV_LINKS = _bool("EXPOSE_DEV_LINKS", False)

        self.SOCKETIO_ASYNC_MODE = os.environ.get("SOCKETIO_ASYNC_MODE", "threading")
        self.SOCKETIO_CORS_ORIGINS = _list("SOCKETIO_CORS_ORIGINS") or None

        self.ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@playzone.local")
        self.ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or None

        self.COMPANY_NAME = os.environ.get("COMPANY_NAME", "PLAYZONE")
        self.CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "contact@playzone.local")
        self.JURISDICTION = os.environ.get("JURISDICTION", "your country")
        self.LEGAL_UPDATED = os.environ.get("LEGAL_UPDATED", "2026-01-01")

        self.BEHIND_PROXY = _bool("BEHIND_PROXY", False)
        self.PREFERRED_URL_SCHEME = os.environ.get("PREFERRED_URL_SCHEME", "http")
        self.SEND_FILE_MAX_AGE_DEFAULT = _int("SEND_FILE_MAX_AGE_DEFAULT", 0)
        self.TRUSTED_HOSTS = _list("TRUSTED_HOSTS") or None


class ProductionConfig(Config):
    DEBUG = False
    TESTING = False
    PREFERRED_URL_SCHEME = "https"

    def __init__(self):
        super().__init__()
        self.SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", True)
        self.REMEMBER_COOKIE_SECURE = self.SESSION_COOKIE_SECURE
        self.BEHIND_PROXY = _bool("BEHIND_PROXY", True)
        self.PREFERRED_URL_SCHEME = os.environ.get("PREFERRED_URL_SCHEME", "https")
        self.SEND_FILE_MAX_AGE_DEFAULT = _int("SEND_FILE_MAX_AGE_DEFAULT", 31536000)
        self.SOCKETIO_ASYNC_MODE = os.environ.get("SOCKETIO_ASYNC_MODE", "gevent")
        self.SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 280,
            "pool_size": _int("DB_POOL_SIZE", 5),
            "max_overflow": _int("DB_MAX_OVERFLOW", 5),
        }


class TestConfig(Config):
    __test__ = False  # not a pytest test class

    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    MAIL_SUPPRESS_SEND = True
    SESSION_MIN_SECONDS = 0

    def __init__(self):
        super().__init__()
        self.TESTING = True
        self.SECRET_KEY = "test-secret"
        self.SQLALCHEMY_DATABASE_URI = "sqlite://"
        self.WTF_CSRF_ENABLED = False
        self.RATELIMIT_ENABLED = False
        self.MAIL_SUPPRESS_SEND = True
        self.SESSION_MIN_SECONDS = 0


def get_config():
    """Pick a config instance from the environment (production when requested)."""
    env = (os.environ.get("FLASK_ENV") or os.environ.get("PZ_ENV") or "").lower()
    if env == "production":
        return ProductionConfig()
    return Config()
