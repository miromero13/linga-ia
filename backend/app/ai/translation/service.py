"""Google Cloud Translation v2 client with process-local coordination."""

from __future__ import annotations

import asyncio
import os
from threading import Lock
from typing import Any, Callable, Protocol

import requests


TRANSLATION_ENDPOINT = "https://translation.googleapis.com/language/translate/v2"
SOURCE_LANGUAGE_CODES = {"quy": "qu", "ayr": "ay"}


class TranslationProvider(Protocol):
    """Provider interface consumed by the translation coordinator."""

    def translate(self, text: str, language_code: str) -> str:
        """Translate source text into Spanish."""
TARGET_LANGUAGE_CODE = "es"
REQUEST_TIMEOUT_SECONDS = 15


class TranslationError(RuntimeError):
    """Raised when Google Cloud Translation cannot be configured or queried."""


class GoogleTranslator:
    """Translate supported source languages through Google Cloud Translation v2."""

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = (api_key if api_key is not None else os.getenv("GOOGLE_TRANSLATE_API_KEY", "")).strip()
        if not self._api_key:
            raise TranslationError(
                "Google Translation is unavailable: set GOOGLE_TRANSLATE_API_KEY in the backend environment."
            )

    def translate(self, text: str, language_code: str) -> str:
        source_code = SOURCE_LANGUAGE_CODES.get(language_code)
        if source_code is None:
            raise TranslationError(f"Unsupported translation language '{language_code}'.")
        if not text.strip():
            return ""

        params = {
            "q": text,
            "source": source_code,
            "target": TARGET_LANGUAGE_CODE,
            "format": "text",
            "key": self._api_key,
        }
        try:
            response = requests.post(
                TRANSLATION_ENDPOINT,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.Timeout as exc:
            raise TranslationError("Google Translation timed out; please retry.") from exc
        except requests.RequestException as exc:
            raise TranslationError(f"Google Translation request failed: {exc}") from exc

        if response.status_code >= 400:
            raise TranslationError(_describe_google_error(response))

        try:
            payload: Any = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError) as exc:
            raise TranslationError("Google Translation returned malformed JSON.") from exc

        try:
            translation = payload["data"]["translations"][0]["translatedText"]
        except (KeyError, IndexError, TypeError) as exc:
            raise TranslationError("Google Translation returned an unexpected response.") from exc
        if not isinstance(translation, str):
            raise TranslationError("Google Translation returned a non-text translation.")
        return translation.strip()


def _describe_google_error(response: requests.Response) -> str:
    detail = ""
    try:
        payload: Any = response.json()
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            detail = error["message"].strip()
    except (ValueError, requests.exceptions.JSONDecodeError):
        pass
    suffix = f": {detail}" if detail else ""
    if response.status_code in {403, 429}:
        return f"Google Translation quota or authorization failed (HTTP {response.status_code}){suffix}"
    return f"Google Translation request failed (HTTP {response.status_code}){suffix}"


class TranslationCoordinator:
    """Create one translator and serialize translation requests per process."""

    def __init__(self, translator_factory: Callable[[], TranslationProvider] | None = None) -> None:
        self._translator_factory = translator_factory or default_translator_factory
        self._translator: GoogleTranslator | None = None
        self._lock = Lock()

    async def translate(self, text: str, language_code: str) -> str:
        return await asyncio.to_thread(self._translate_sync, text, language_code)

    def _translate_sync(self, text: str, language_code: str) -> str:
        with self._lock:
            if self._translator is None:
                self._translator = self._translator_factory()
            return self._translator.translate(text, language_code)


def default_translator_factory() -> GoogleTranslator:
    return GoogleTranslator()
