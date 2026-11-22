"""Stable interfaces used by the offline ASR evaluation harness."""

from pathlib import Path
from typing import Protocol


class ASRAdapter(Protocol):
    """Minimal adapter contract required by the evaluation runner."""

    name: str

    def transcribe(self, audio_path: Path, language_code: str) -> str:
        """Return a transcription for one local audio file."""
