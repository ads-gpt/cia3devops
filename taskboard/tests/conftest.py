import pytest

from app import create_app


@pytest.fixture()
def app():
    return create_app({"DATABASE_URL": "sqlite:///:memory:", "APP_VERSION": "test", "GIT_SHA": "abc1234"})


@pytest.fixture()
def client(app):
    return app.test_client()
