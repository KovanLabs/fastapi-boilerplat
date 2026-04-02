import os

os.environ.setdefault("SKIP_STARTUP_DB", "true")
os.environ.setdefault("REDIS_ENABLED", "false")
os.environ.setdefault("OTEL_ENABLED", "false")
os.environ.setdefault("AUTH_PROVIDER", "custom_jwt")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.setdefault("RATE_LIMIT_REQUESTS", "50")
os.environ.setdefault("RATE_LIMIT_WINDOW_SECONDS", "60")
os.environ.setdefault("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

from fastapi.testclient import TestClient

from app.main import app


import pytest


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
