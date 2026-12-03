"""Production-configuration checks: proxy, cookies, Postgres URLs, health."""

import pytest

from playzone import create_app
from playzone.config import (
    Config,
    ProductionConfig,
    TestConfig,
    database_url,
    get_config,
)


def test_database_url_normalises_managed_postgres(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    assert database_url() == "postgresql+psycopg://u:p@host:5432/db"

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host:5432/db")
    assert database_url() == "postgresql+psycopg://u:p@host:5432/db"

    # Already-normalised URLs must not be double-prefixed.
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host/db")
    assert database_url() == "postgresql+psycopg://u:p@host/db"


def test_database_url_defaults_to_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert database_url() == "sqlite:///playzone.db"


def test_get_config_selects_production(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    assert isinstance(get_config(), ProductionConfig)

    monkeypatch.setenv("FLASK_ENV", "development")
    assert isinstance(get_config(), Config)
    assert not isinstance(get_config(), ProductionConfig)

    monkeypatch.delenv("FLASK_ENV", raising=False)
    monkeypatch.setenv("PZ_ENV", "production")
    assert isinstance(get_config(), ProductionConfig)


def test_production_defaults_are_hardened(monkeypatch):
    for name in ("SESSION_COOKIE_SECURE", "BEHIND_PROXY", "SOCKETIO_ASYNC_MODE"):
        monkeypatch.delenv(name, raising=False)
    cfg = ProductionConfig()
    assert cfg.DEBUG is False
    assert cfg.TESTING is False
    assert cfg.SESSION_COOKIE_SECURE is True
    assert cfg.REMEMBER_COOKIE_SECURE is True
    assert cfg.BEHIND_PROXY is True
    assert cfg.PREFERRED_URL_SCHEME == "https"
    assert cfg.SOCKETIO_ASYNC_MODE == "gevent"


def test_production_rejects_weak_secret(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "dev-insecure-secret-change-me")
    with pytest.raises(RuntimeError):
        create_app()


def test_production_accepts_strong_secret(monkeypatch, tmp_path):
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "x" * 64)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'prod.db'}")
    monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
    monkeypatch.setenv("SOCKETIO_ASYNC_MODE", "threading")
    app = create_app()
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["BEHIND_PROXY"] is True


def test_health_endpoint(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["database"] is True


def test_assets_are_cache_busted(client):
    html = client.get("/").get_data(as_text=True)
    assert "?v=" in html
    assert "css/main.css?v=" in html


def test_hsts_sent_over_https(client):
    response = client.get("/", base_url="https://playzone.test")
    assert "max-age=31536000" in response.headers.get("Strict-Transport-Security", "")


def test_socketio_cors_defaults_to_same_origin(monkeypatch):
    monkeypatch.delenv("SOCKETIO_CORS_ORIGINS", raising=False)
    assert Config().SOCKETIO_CORS_ORIGINS is None


def test_test_config_keeps_csrf_off():
    assert TestConfig.WTF_CSRF_ENABLED is False
    assert TestConfig.SQLALCHEMY_DATABASE_URI == "sqlite://"


def test_dev_links_are_disabled_by_default(monkeypatch):
    monkeypatch.delenv("EXPOSE_DEV_LINKS", raising=False)
    assert Config().EXPOSE_DEV_LINKS is False
    assert ProductionConfig().EXPOSE_DEV_LINKS is False


def test_forgot_does_not_leak_reset_link(client, user):
    response = client.post("/api/v1/auth/forgot", json={"email": "player@example.com"})
    assert response.status_code == 200
    assert response.get_json() == {"ok": True}


def test_register_does_not_leak_verify_link(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "leak@example.com",
            "username": "leakcheck",
            "password": "Password123",
        },
    )
    assert response.status_code == 201, response.get_json()
    body = response.get_json()
    assert "dev_verify_link" not in body
    assert body["verification_sent"] is False
