import os

import pytest
from flask import g

from playzone import create_app
from playzone.config import TestConfig
from playzone.extensions import db
from playzone.seed import seed_all


class PostgresTestConfig(TestConfig):
    """Opt-in: run the whole suite against PostgreSQL.

    PZ_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55432/playzone_test
    """

    __test__ = False
    SQLALCHEMY_DATABASE_URI = os.environ.get("PZ_TEST_DATABASE_URL") or "sqlite://"


APP_CONFIG = (
    PostgresTestConfig if os.environ.get("PZ_TEST_DATABASE_URL") else TestConfig
)


@pytest.fixture()
def app():
    app = create_app(APP_CONFIG)
    with app.app_context():
        db.create_all()
        seed_all()

        @app.after_request
        def _clear_login_cache(response):
            # Flask-Login caches current_user on g. In production every request
            # gets a fresh app context; the test harness keeps one app context
            # for the whole test, so clear the cache to emulate that.
            g.pop("_login_user", None)
            return response

        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def user(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "player@example.com",
            "username": "player",
            "password": "Password123",
        },
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["state"]["user"]


@pytest.fixture()
def admin(client):
    from playzone.models import User
    from playzone.security import hash_password

    user = User(
        email="admin@example.com",
        username="admin",
        password_hash=hash_password("Admin12345"),
        role="admin",
        email_verified=True,
    )
    db.session.add(user)
    db.session.commit()
    return user
