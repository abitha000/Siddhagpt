import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def configure_test_admin_key(monkeypatch):
    """Provide a deterministic admin key for protected-route API tests."""
    monkeypatch.setattr(settings, "admin_api_key", "test-secret")
