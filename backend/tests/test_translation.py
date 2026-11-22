import pytest
import requests

from app.ai.translation import GoogleTranslator, TranslationCoordinator, TranslationError


def test_google_translation_maps_language_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_TRANSLATE_API_KEY", "test-key")
    response = type("Response", (), {"status_code": 200, "json": lambda self: {"data": {"translations": [{"translatedText": "hola"}]}}})()
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(requests, "post", lambda url, **kwargs: calls.append(kwargs) or response)

    assert GoogleTranslator().translate("rimay", "quy") == "hola"
    assert calls[0]["params"] == {"q": "rimay", "source": "qu", "target": "es", "format": "text", "key": "test-key"}


def test_google_translation_succeeds_through_coordinator(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_TRANSLATE_API_KEY", "test-key")
    response = type("Response", (), {"status_code": 200, "json": lambda self: {"data": {"translations": [{"translatedText": "hola"}]}}})()
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: response)

    assert __import__("asyncio").run(TranslationCoordinator().translate("rimay", "ayr")) == "hola"


def test_google_translation_requires_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_TRANSLATE_API_KEY", raising=False)

    with pytest.raises(TranslationError, match="GOOGLE_TRANSLATE_API_KEY"):
        GoogleTranslator()


def test_google_translation_reports_google_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_TRANSLATE_API_KEY", "test-key")
    response = type("Response", (), {"status_code": 429, "json": lambda self: {"error": {"message": "Quota exceeded"}}})()
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: response)

    with pytest.raises(TranslationError, match="quota|Quota exceeded"):
        GoogleTranslator().translate("rimay", "quy")


def test_google_translation_rejects_malformed_response(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_TRANSLATE_API_KEY", "test-key")
    response = type("Response", (), {"status_code": 200, "json": lambda self: {"data": {}}})()
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: response)

    with pytest.raises(TranslationError, match="unexpected response"):
        GoogleTranslator().translate("rimay", "quy")
