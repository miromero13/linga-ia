import pytest

from app.core.config import Settings


@pytest.fixture
def safe_settings_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-characters")
    monkeypatch.setenv("AUDIT_ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    monkeypatch.setenv("AUDIT_VIEW_KEY", "different-view-key")
    for name in ("OPENAI_TRANSCRIPTION_MODEL", "OPENAI_TRANSLATION_MODEL", "OPENAI_SPEECH_MODEL", "OPENAI_SPEECH_VOICE"):
        monkeypatch.delenv(name, raising=False)


def test_pipeline_settings_defaults_are_separate_from_legacy(safe_settings_env):
    configured = Settings.from_environment()
    assert configured.openai_transcription_model == "gpt-transcribe"
    assert configured.openai_translation_model == "gpt-6-luna"
    assert configured.openai_speech_model == "gpt-4o-mini-tts"
    assert configured.openai_speech_voice == "marin"
    assert configured.pipeline_configuration_valid
    assert configured.translator_configuration_valid


@pytest.mark.parametrize("name", ["OPENAI_TRANSCRIPTION_MODEL", "OPENAI_TRANSLATION_MODEL", "OPENAI_SPEECH_MODEL", "OPENAI_SPEECH_VOICE"])
def test_invalid_pipeline_setting_disables_only_pipeline(safe_settings_env, monkeypatch, name):
    monkeypatch.setenv(name, "not a safe provider setting")
    configured = Settings.from_environment()
    assert not configured.pipeline_configuration_valid
    assert configured.translator_configuration_valid
