"""Lazy local Meta MMS adapter for complete 16 kHz mono recordings."""

from __future__ import annotations

from typing import Any, Iterable


DEFAULT_MODEL_ID = "facebook/mms-1b-all"
DEFAULT_LANGUAGE_CODES = ("ayr", "quy")


class MMSAdapterError(RuntimeError):
    """Raised when MMS dependencies, model resources, or inference fail."""


def _pcm_to_waveform(pcm_data: bytes) -> Any:
    import numpy as np

    return np.frombuffer(pcm_data, dtype="<i2").astype(np.float32) / np.float32(32_768.0)


class MMSAdapter:
    """Reuse one MMS base model while caching one processor per language."""

    name = "mms"

    def __init__(self, model_id: str = DEFAULT_MODEL_ID, device: str = "cpu") -> None:
        if not isinstance(model_id, str) or not model_id.strip():
            raise MMSAdapterError("MMS model ID must be a non-empty string.")
        if not isinstance(device, str) or not device.strip():
            raise MMSAdapterError("MMS device must be a non-empty device name.")
        try:
            from transformers import AutoProcessor, Wav2Vec2ForCTC
        except Exception as exc:
            raise MMSAdapterError(
                "MMS dependencies are unavailable. Install the optional ASR extra "
                "with .venv/bin/python -m pip install -e '.[asr]'."
            ) from exc
        try:
            import torch
        except Exception as exc:
            raise MMSAdapterError("MMS requires PyTorch; install the optional ASR extra.") from exc

        self.model_id = model_id.strip()
        self.device = device.strip()
        self._processor_factory = AutoProcessor.from_pretrained
        self._model_factory = Wav2Vec2ForCTC.from_pretrained
        self._torch = torch
        self._model: Any | None = None
        self._processors: dict[str, Any] = {}
        self._active_language: str | None = None

    def load_languages(self, language_codes: Iterable[str]) -> None:
        for language_code in sorted(set(language_codes)):
            self._get_processor(language_code)

    def _get_processor(self, language_code: str) -> Any:
        language_code = language_code.strip()
        if language_code not in DEFAULT_LANGUAGE_CODES:
            raise MMSAdapterError(f"Unsupported MMS language '{language_code}'.")
        cached = self._processors.get(language_code)
        if cached is not None:
            return cached
        try:
            processor = self._processor_factory(self.model_id, target_lang=language_code)
            if self._model is None:
                self._model = self._model_factory(
                    self.model_id,
                    target_lang=language_code,
                    ignore_mismatched_sizes=True,
                )
                self._model.to(self.device)
                self._model.eval()
            else:
                self._model.load_adapter(language_code)
        except Exception as exc:
            raise MMSAdapterError(
                f"Could not load MMS model '{self.model_id}' for language '{language_code}'. "
                "Verify the model is cached or that the runtime can download it."
            ) from exc
        self._processors[language_code] = processor
        self._active_language = language_code
        return processor

    def _activate_language(self, language_code: str) -> Any:
        processor = self._get_processor(language_code)
        if self._active_language != language_code:
            try:
                self._model.load_adapter(language_code)
                self._active_language = language_code
            except Exception as exc:
                raise MMSAdapterError(
                    f"Could not activate MMS language adapter '{language_code}'."
                ) from exc
        return processor

    def transcribe_pcm(
        self,
        pcm_data: bytes,
        language_code: str,
        sample_rate_hz: int = 16_000,
        channels: int = 1,
    ) -> str:
        if not isinstance(pcm_data, (bytes, bytearray, memoryview)):
            raise MMSAdapterError("In-memory PCM audio must be bytes-like.")
        if sample_rate_hz != 16_000 or channels != 1:
            raise MMSAdapterError("In-memory PCM audio must be 16000 Hz mono audio.")
        pcm_bytes = bytes(pcm_data)
        if not pcm_bytes or len(pcm_bytes) % 2:
            raise MMSAdapterError("In-memory PCM audio must contain complete 16-bit samples.")
        processor = self._activate_language(language_code)
        try:
            inputs = processor(_pcm_to_waveform(pcm_bytes), sampling_rate=16_000, return_tensors="pt")
            inputs = {key: value.to(self._model.device) for key, value in inputs.items()}
            with self._torch.no_grad():
                logits = self._model(**inputs).logits
            token_ids = self._torch.argmax(logits, dim=-1)[0]
            return str(processor.decode(token_ids)).strip()
        except MMSAdapterError:
            raise
        except Exception as exc:
            raise MMSAdapterError(
                f"MMS inference failed for language '{language_code}': {exc}"
            ) from exc
