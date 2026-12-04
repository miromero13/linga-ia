"""Local NLLB translation provider with process-local coordination."""

from __future__ import annotations

import asyncio
from threading import Lock
from typing import Any, Callable, Protocol

from ...core.config import settings
from .training_store import active_checkpoint


DEFAULT_MODEL_ID = "facebook/nllb-200-distilled-600M"
SOURCE_LANGUAGE_CODES = {"quy": "quy_Latn", "ayr": "ayr_Latn"}
TARGET_LANGUAGE_CODE = "spa_Latn"
MAX_NEW_TOKENS = 200
NO_REPEAT_NGRAM_SIZE = 3
REPETITION_PENALTY = 1.05
NUM_BEAMS = 4


class TranslationProvider(Protocol):
    """Provider interface consumed by the translation coordinator."""

    def translate(self, text: str, language_code: str) -> str:
        """Translate source text into Spanish."""


class TranslationError(RuntimeError):
    """Raised when local translation dependencies, models or inference fail."""


class NLLBTranslator:
    """Translate supported indigenous languages with a locally cached NLLB model."""

    name = "nllb-local"

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL_ID,
        device: str = "cpu",
        tokenizer_factory: Callable[..., Any] | None = None,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        if not isinstance(model_id, str) or not model_id.strip():
            raise TranslationError("Translation model ID must be a non-empty string.")
        if not isinstance(device, str) or not device.strip():
            raise TranslationError("Translation device must be a non-empty device name.")

        try:
            if tokenizer_factory is None or model_factory is None:
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

                tokenizer_factory = tokenizer_factory or AutoTokenizer.from_pretrained
                model_factory = model_factory or AutoModelForSeq2SeqLM.from_pretrained
        except Exception as exc:
            raise TranslationError(
                "Local NLLB translation dependencies are unavailable. Install the optional ASR extra."
            ) from exc

        self.model_id = model_id.strip()
        self.device = device.strip()
        self._tokenizer = None
        self._model = None
        try:
            self._tokenizer = tokenizer_factory(self.model_id)
            self._model = model_factory(self.model_id)
            self._model.to(self.device)
            self._model.eval()
        except Exception as exc:
            raise TranslationError(
                f"Could not load local NLLB translation model '{self.model_id}'."
            ) from exc

    def translate(self, text: str, language_code: str) -> str:
        source_code = SOURCE_LANGUAGE_CODES.get(language_code)
        if source_code is None:
            raise TranslationError(f"Unsupported translation language '{language_code}'.")
        if not text.strip():
            return ""
        if self._tokenizer is None or self._model is None:
            raise TranslationError("Local NLLB translation model is not loaded.")

        try:
            self._tokenizer.src_lang = source_code
            inputs = self._tokenizer(
                text,
                return_tensors="pt",
                truncation=True,
                max_length=512,
            )
            model_inputs = {
                key: value.to(self._model.device) for key, value in inputs.items()
            }
            generated = self._model.generate(
                **model_inputs,
                forced_bos_token_id=self._language_id(TARGET_LANGUAGE_CODE),
                max_new_tokens=MAX_NEW_TOKENS,
                num_beams=NUM_BEAMS,
                no_repeat_ngram_size=NO_REPEAT_NGRAM_SIZE,
                repetition_penalty=REPETITION_PENALTY,
                early_stopping=True,
            )
            translation = self._tokenizer.batch_decode(
                generated,
                skip_special_tokens=True,
            )[0]
        except TranslationError:
            raise
        except Exception as exc:
            raise TranslationError(
                f"Local NLLB translation failed for language '{language_code}'."
            ) from exc
        return str(translation).strip()

    def _language_id(self, language_code: str) -> int:
        language_map = getattr(self._tokenizer, "lang_code_to_id", None)
        if isinstance(language_map, dict) and language_code in language_map:
            return int(language_map[language_code])

        get_lang_id = getattr(self._tokenizer, "get_lang_id", None)
        if callable(get_lang_id):
            return int(get_lang_id(language_code))

        token_id = self._tokenizer.convert_tokens_to_ids(language_code)
        if not isinstance(token_id, int) or token_id < 0:
            raise TranslationError(f"Could not resolve NLLB language code '{language_code}'.")
        return token_id


LocalNLLBTranslator = NLLBTranslator


class TranslationCoordinator:
    """Create one local translator and serialize model inference per process."""

    def __init__(
        self,
        translator_factory: Callable[[], TranslationProvider] | None = None,
    ) -> None:
        self._translator_factory = translator_factory or default_translator_factory
        self._custom_factory = translator_factory is not None
        self._selection: str | None = None
        self._translator: TranslationProvider | None = None
        self._lock = Lock()

    async def translate(self, text: str, language_code: str) -> str:
        return await asyncio.to_thread(self._translate_sync, text, language_code)

    def _translate_sync(self, text: str, language_code: str) -> str:
        with self._lock:
            # Only Quechua was fine-tuned. Existing Aymara behavior must keep
            # using the configured base rather than the Quechua checkpoint.
            active = active_checkpoint() if language_code == "quy" and not self._custom_factory else None
            selection = active[0] if active else "base"
            if self._translator is None or selection != self._selection:
                candidate = NLLBTranslator(model_id=active[1], device=settings.translation_device) if active else self._translator_factory()
                self._translator = candidate
                self._selection = selection
            return self._translator.translate(text, language_code)


def default_translator_factory() -> NLLBTranslator:
    return NLLBTranslator(
        model_id=settings.translation_model_id,
        device=settings.translation_device,
    )
