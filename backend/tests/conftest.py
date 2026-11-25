import base64
import os

import pytest


os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-characters")
os.environ.setdefault("AUDIT_ENCRYPTION_KEY", base64.urlsafe_b64encode(b"0" * 32).decode())
os.environ.setdefault("AUDIT_VIEW_KEY", "test-audit-view-key")

from app.core.config import settings


@pytest.fixture(autouse=True)
def isolated_audit_storage(tmp_path):
    previous_path = settings.audit_storage_path
    object.__setattr__(settings, "audit_storage_path", str(tmp_path / "audit.enc"))
    yield
    object.__setattr__(settings, "audit_storage_path", previous_path)
