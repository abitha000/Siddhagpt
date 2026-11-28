"""Shared test configuration for protected knowledge endpoints."""

from app.core.admin_auth import require_admin
from app.main import app

# Unit tests exercise endpoint behavior, not production credential verification.
app.dependency_overrides[require_admin] = lambda: None
