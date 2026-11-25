import pytest

from app.core.config import Settings


def test_jwt_secret_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "test-encryption-key")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "test-view-key")

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings.from_environment()


def test_audit_keys_are_required_and_distinct(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-characters")
    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "view")
    with pytest.raises(ValueError, match="AUDIT_ENCRYPTION_KEY"):
        Settings.from_environment()

    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "same")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "same")
    with pytest.raises(ValueError, match="must be different"):
        Settings.from_environment()


def test_translation_model_settings_are_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-characters")
    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "different-view-key")
    monkeypatch.setenv("TRANSLATION_MODEL_ID", "local/test-nllb")
    monkeypatch.setenv("TRANSLATION_DEVICE", "cpu")

    settings = Settings.from_environment()

    assert settings.translation_model_id == "local/test-nllb"
    assert settings.translation_device == "cpu"


def test_non_local_environments_require_secure_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-characters")
    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "different-view-key")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECURE_COOKIES", "false")

    with pytest.raises(ValueError, match="SECURE_COOKIES"):
        Settings.from_environment()
