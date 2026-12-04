"""Stateless, process-local orchestration for complete-audio ASR inference."""

from __future__ import annotations

import asyncio
import os
from threading import Lock
from typing import Callable, Protocol


class LiveASRAdapter(Protocol):
    """The in-memory adapter operations required by the live transport."""

    def load_languages(self, language_codes: list[str]) -> None:
        """Load the requested language pipelines."""

    def transcribe_pcm(
        self,
        pcm_data: bytes,
        language_code: str,
        sample_rate_hz: int = 16_000,
        channels: int = 1,
    ) -> str:
        """Transcribe signed 16-bit little-endian PCM held in memory."""


def default_adapter_factory() -> LiveASRAdapter:
    """Use trained Quechua Whisper when available; retain lazy MMS fallback."""

    from .mms import DEFAULT_MODEL_ID, MMSAdapter
    from .trained import SwitchingASRAdapter

    return SwitchingASRAdapter(lambda: MMSAdapter(
        model_id=os.getenv('MMS_MODEL', DEFAULT_MODEL_ID),
        device=os.getenv('MMS_DEVICE', 'cpu'),
    ))


class LiveASRCoordinator:
    """Cache one adapter in process memory and serialize model operations.

    The adapter is created and language pipeline loaded lazily from ``ensure_language``. Inference is
    always dispatched through ``asyncio.to_thread`` so model work does not
    block the event loop. A single lock protects adapter initialization,
    language-bundle loading, and inference across WebSocket connections.
    """

    def __init__(
        self, adapter_factory: Callable[[], LiveASRAdapter] = default_adapter_factory
    ) -> None:
        self._adapter_factory = adapter_factory
        self._adapter: LiveASRAdapter | None = None
        self._loaded_languages: set[str] = set()
        self._active_captures = 0
        self._operation_lock = Lock()

    async def ensure_language(self, language_code: str) -> LiveASRAdapter:
        """Create and lazily load one language pipeline off the event loop."""

        return await asyncio.to_thread(self._load_sync, language_code)

    async def transcribe(
        self,
        pcm_data: bytes,
        language_code: str,
        sample_rate_hz: int = 16_000,
        channels: int = 1,
    ) -> str:
        """Run one serialized in-memory inference off the event loop."""

        return await asyncio.to_thread(
            self._transcribe_sync,
            pcm_data,
            language_code,
            sample_rate_hz,
            channels,
        )

    def begin_capture(self, language_code: str) -> None:
        """Reserve a loaded language pipeline for one active capture."""

        with self._operation_lock:
            if language_code not in self._loaded_languages:
                raise RuntimeError(
                    f"Language pipeline '{language_code}' is not loaded."
                )
            self._active_captures += 1

    def end_capture(self) -> None:
        """Release one capture reservation without unloading the adapter."""

        with self._operation_lock:
            if self._active_captures > 0:
                self._active_captures -= 1

    def _refresh_idle(self) -> bool:
        if self._adapter is None or self._active_captures:
            return False
        refresh = getattr(self._adapter, 'refresh', None)
        if callable(refresh) and refresh():
            self._loaded_languages.discard('quy')
            return True
        return False

    def _load_sync(self, language_code: str) -> LiveASRAdapter:
        with self._operation_lock:
            self._refresh_idle()
            if language_code in self._loaded_languages and self._adapter is not None:
                return self._adapter
            if self._adapter is None:
                self._adapter = self._adapter_factory()
            self._adapter.load_languages([language_code])
            self._loaded_languages.add(language_code)
            return self._adapter

    def _transcribe_sync(
        self,
        pcm_data: bytes,
        language_code: str,
        sample_rate_hz: int,
        channels: int,
    ) -> str:
        with self._operation_lock:
            if self._adapter is None:
                raise RuntimeError("The live ASR adapter is not loaded.")
            if self._refresh_idle() and language_code == 'quy':
                self._adapter.load_languages([language_code])
                self._loaded_languages.add(language_code)
            return self._adapter.transcribe_pcm(
                pcm_data,
                language_code,
                sample_rate_hz=sample_rate_hz,
                channels=channels,
            )
