from types import SimpleNamespace

import numpy as np
import pytest

from app.ai.asr.mms import MMSAdapter, MMSAdapterError


def test_mms_caches_base_model_and_language_processors() -> None:
    adapter = object.__new__(MMSAdapter)
    adapter.model_id = "facebook/mms-1b-all"
    adapter._processors = {}
    adapter._model = None
    adapter.device = "cpu"
    adapter._model_factory = lambda *args, **kwargs: FakeModel()
    adapter._processor_factory = lambda *args, **kwargs: FakeProcessor()

    adapter.load_languages(["quy", "quy", "ayr"])

    assert adapter._model is not None
    assert adapter._model.load_adapter_calls == ["quy"]
    assert set(adapter._processors) == {"quy", "ayr"}


def test_mms_rejects_incomplete_pcm_without_inference() -> None:
    adapter = object.__new__(MMSAdapter)
    with pytest.raises(MMSAdapterError, match="complete 16-bit samples"):
        adapter.transcribe_pcm(b"\x00", "quy")


class FakeProcessor:
    def __call__(self, waveform: np.ndarray, **kwargs: object) -> dict[str, object]:
        assert waveform.dtype == np.float32
        return {"input_values": SimpleNamespace(to=lambda device: "input")}

    def decode(self, token_ids: object) -> str:
        return "original text"


class FakeModel:
    device = "cpu"

    def __init__(self) -> None:
        self.load_adapter_calls: list[str] = []

    def to(self, device: str) -> None:
        self.device = device

    def eval(self) -> None:
        pass

    def load_adapter(self, language_code: str) -> None:
        self.load_adapter_calls.append(language_code)
