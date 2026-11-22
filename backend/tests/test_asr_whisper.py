from types import SimpleNamespace
import sys
from pathlib import Path

import numpy as np
import pytest

from app.ai.asr.whisper import DEFAULT_MODEL_IDS, WhisperAdapter, WhisperAdapterError


def test_default_models_are_configured_for_supported_languages() -> None:
    assert DEFAULT_MODEL_IDS == {
        "quy": "pollitoconpapass/whisper-small-cuzco-quechua",
        "ayr": "Omar-Condori/whisper-small-aymara",
    }


def test_transcribe_pcm_validates_complete_samples_without_inference() -> None:
    adapter = object.__new__(WhisperAdapter)
    with pytest.raises(WhisperAdapterError, match="complete 16-bit samples"):
        adapter.transcribe_pcm(b"\x00", "quy")


def test_transcribe_pcm_converts_signed_little_endian_samples() -> None:
    adapter = object.__new__(WhisperAdapter)
    captured: dict[str, object] = {}
    adapter._infer = lambda waveform, language_code, source: captured.update(
        waveform=waveform, language_code=language_code, source=source
    ) or "ok"

    assert adapter.transcribe_pcm(b"\x00\x40\x00\x60", "ayr") == "ok"
    assert isinstance(captured["waveform"], np.ndarray)
    np.testing.assert_array_equal(captured["waveform"], np.array([0.5, 0.75], dtype=np.float32))
    assert captured["waveform"].dtype == np.float32
    assert captured["language_code"] == "ayr"
    assert captured["source"] == "in-memory PCM audio"


def test_infer_passes_pcm_waveform_array_and_sample_rate_to_pipeline() -> None:
    adapter = object.__new__(WhisperAdapter)
    adapter.model_ids = DEFAULT_MODEL_IDS
    captured: dict[str, object] = {}
    adapter._pipelines = {"quy": lambda payload: captured.update(payload) or {"text": "ok"}}

    assert adapter._infer(np.array([0.0, 0.5], dtype=np.float32), "quy", "source") == "ok"
    assert isinstance(captured["raw"], np.ndarray)
    np.testing.assert_array_equal(captured["raw"], np.array([0.0, 0.5], dtype=np.float32))
    assert captured["raw"].dtype == np.float32
    assert captured["sampling_rate"] == 16_000


def test_transcribe_passes_decoded_float32_array_to_pipeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"placeholder")
    decoded = np.array([[0.25], [-0.5]], dtype=np.float32)
    fake_soundfile = SimpleNamespace(read=lambda *args, **kwargs: (decoded, 16_000))
    monkeypatch.setitem(sys.modules, "soundfile", fake_soundfile)

    adapter = object.__new__(WhisperAdapter)
    adapter.model_ids = DEFAULT_MODEL_IDS
    captured: dict[str, object] = {}
    adapter._pipelines = {"quy": lambda payload: captured.update(payload) or "ok"}

    assert adapter.transcribe(audio_path, "quy") == "ok"
    assert isinstance(captured["raw"], np.ndarray)
    np.testing.assert_array_equal(captured["raw"], np.array([0.25, -0.5], dtype=np.float32))
    assert captured["raw"].dtype == np.float32
    assert captured["sampling_rate"] == 16_000


def test_pipeline_loading_is_lazy_and_cached() -> None:
    calls: list[tuple[object, ...]] = []
    adapter = object.__new__(WhisperAdapter)
    adapter.model_ids = DEFAULT_MODEL_IDS
    adapter._pipelines = {}
    adapter._pipeline_factory = lambda *args, **kwargs: calls.append((args, kwargs)) or "pipeline"
    adapter.device = "cpu"

    assert calls == []
    assert adapter._get_pipeline("quy") == "pipeline"
    assert adapter._get_pipeline("quy") == "pipeline"
    assert len(calls) == 1
    assert calls[0][0] == ("automatic-speech-recognition",)
    assert calls[0][1] == {"model": DEFAULT_MODEL_IDS["quy"], "device": "cpu"}


def test_pipeline_loading_errors_are_actionable() -> None:
    adapter = object.__new__(WhisperAdapter)
    adapter.model_ids = DEFAULT_MODEL_IDS
    adapter._pipelines = {}
    adapter._pipeline_factory = SimpleNamespace(__call__=lambda *args: None)

    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("download failed")

    adapter._pipeline_factory = broken
    with pytest.raises(WhisperAdapterError, match="Could not load Whisper model"):
        adapter._get_pipeline("quy")
