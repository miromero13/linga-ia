"""Lazy Transformers Whisper adapter for local 16 kHz mono audio."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable


DEFAULT_MODEL_IDS = {
    "quy": "pollitoconpapass/whisper-small-cuzco-quechua",
    "ayr": "Omar-Condori/whisper-small-aymara",
}


class WhisperAdapterError(RuntimeError):
    """Raised when Whisper dependencies, models, audio, or inference fail."""


def _pcm_to_waveform(pcm_data: bytes) -> Any:
    import numpy as np

    return np.frombuffer(pcm_data, dtype="<i2").astype(np.float32) / np.float32(32_768.0)


class WhisperAdapter:
    """Run one Transformers automatic-speech-recognition pipeline per language."""

    name = "whisper"

    def __init__(
        self,
        model_ids: dict[str, str] | None = None,
        device: str = "cpu",
    ) -> None:
        self.model_ids = dict(model_ids or DEFAULT_MODEL_IDS)
        if any(not isinstance(value, str) or not value.strip() for value in self.model_ids.values()):
            raise WhisperAdapterError("Whisper model IDs must be non-empty strings.")
        if not isinstance(device, str) or not device.strip():
            raise WhisperAdapterError("Whisper device must be a non-empty device name.")
        try:
            from transformers import pipeline
        except Exception as exc:
            raise WhisperAdapterError(
                "Whisper dependencies are unavailable. Install the optional ASR extra "
                "with .venv/bin/python -m pip install -e '.[asr]'."
            ) from exc
        self.device = device.strip()
        self._pipeline_factory = pipeline
        self._pipelines: dict[str, Any] = {}

    def load_languages(self, language_codes: Iterable[str]) -> None:
        for language_code in sorted(set(language_codes)):
            self._get_pipeline(language_code)

    def _get_pipeline(self, language_code: str) -> Any:
        language_code = language_code.strip()
        if language_code not in self.model_ids:
            raise WhisperAdapterError(f"Unsupported ASR language '{language_code}'.")
        cached = self._pipelines.get(language_code)
        if cached is not None:
            return cached
        model_id = self.model_ids[language_code].strip()
        try:
            recognizer = self._pipeline_factory(
                "automatic-speech-recognition",
                model=model_id,
                device=self.device,
            )
        except Exception as exc:
            raise WhisperAdapterError(
                f"Could not load Whisper model '{model_id}' for language '{language_code}'. "
                "Verify the model ID, network or model cache, and runtime device."
            ) from exc
        self._pipelines[language_code] = recognizer
        return recognizer

    def transcribe(self, audio_path: Path, language_code: str) -> str:
        path = Path(audio_path)
        if not path.is_file():
            raise WhisperAdapterError(f"Audio file does not exist or is not regular: {path}")
        try:
            import soundfile
            audio, sample_rate = soundfile.read(str(path), always_2d=True, dtype="float32")
        except Exception as exc:
            raise WhisperAdapterError(f"Could not decode local audio '{path}': {exc}") from exc
        if int(sample_rate) != 16_000:
            raise WhisperAdapterError(f"Audio '{path}' must have a 16000 Hz sample rate.")
        if getattr(audio, "ndim", None) != 2 or audio.shape[1] != 1:
            raise WhisperAdapterError(f"Audio '{path}' must be mono.")
        import numpy as np

        return self._infer(
            np.asarray(audio[:, 0], dtype=np.float32), language_code, f"'{path}'"
        )

    def transcribe_pcm(
        self,
        pcm_data: bytes,
        language_code: str,
        sample_rate_hz: int = 16_000,
        channels: int = 1,
    ) -> str:
        if not isinstance(pcm_data, (bytes, bytearray, memoryview)):
            raise WhisperAdapterError("In-memory PCM audio must be bytes-like.")
        if isinstance(sample_rate_hz, bool) or sample_rate_hz != 16_000:
            raise WhisperAdapterError("In-memory PCM audio must use a 16000 Hz sample rate.")
        if isinstance(channels, bool) or channels != 1:
            raise WhisperAdapterError("In-memory PCM audio must contain exactly one channel.")
        pcm_bytes = bytes(pcm_data)
        if not pcm_bytes or len(pcm_bytes) % 2:
            raise WhisperAdapterError("In-memory PCM audio must contain complete 16-bit samples.")
        return self._infer(_pcm_to_waveform(pcm_bytes), language_code, "in-memory PCM audio")

    def _infer(self, waveform: Any, language_code: str, source: str) -> str:
        try:
            result = self._get_pipeline(language_code)({"raw": waveform, "sampling_rate": 16_000})
            if isinstance(result, dict):
                return str(result.get("text", "")).strip()
            return str(result).strip()
        except WhisperAdapterError:
            raise
        except Exception as exc:
            raise WhisperAdapterError(
                f"Whisper inference failed for {source} with language '{language_code}': {exc}"
            ) from exc
