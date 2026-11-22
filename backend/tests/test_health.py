import asyncio
import struct
from typing import Any

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.ai.asr.live import LiveASRCoordinator
from app.ai.asr.segmentation import CHUNK_BYTES
from app.main import app

client = TestClient(app)


class FakeLiveAdapter:
    def load_languages(self, language_codes: list[str]) -> None:
        assert language_codes in [["ayr"], ["quy"]]

    def transcribe_pcm(self, pcm_data: bytes, language_code: str, **kwargs: Any) -> str:
        assert len(pcm_data) <= CHUNK_BYTES
        return f"{language_code}:{len(pcm_data)}"


class FakeTranslator:
    def __init__(self, translation: str = "translated text") -> None:
        self.translation = translation
        self.calls: list[tuple[str, str]] = []

    async def translate(self, text: str, language_code: str) -> str:
        self.calls.append((text, language_code))
        return self.translation


@pytest.fixture(autouse=True)
def fake_live_asr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "live_asr", LiveASRCoordinator(FakeLiveAdapter))


def audio_start(language_code: str = "quy") -> dict[str, object]:
    return {
        "type": "audio_start",
        "encoding": "pcm_s16le",
        "sample_rate_hz": 16_000,
        "channels": 1,
        "language_code": language_code,
        "timeslice_ms": 500,
    }


def audio_frame(sequence: int, payload: bytes) -> bytes:
    return struct.pack("<4sBBHI", b"LGA1", 1, 0, 0, sequence) + payload


def start(websocket: Any, language_code: str = "quy") -> None:
    websocket.send_json(audio_start(language_code))
    loading = websocket.receive_json()
    assert loading["type"] == "asr_loading"
    assert loading["language_code"] == language_code
    assert websocket.receive_json()["type"] == "audio_ready"


def test_health_returns_stable_payload() -> None:
    assert client.get("/health").json() == {"status": "ok", "service": "lingaia-backend"}


def test_transcribe_returns_mms_text_and_translation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_translator = FakeTranslator()
    monkeypatch.setattr(main_module, "translator", fake_translator)
    response = client.post(
        "/transcribe?language_code=quy",
        content=b"\xd0\x07" * 100,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source_text": "quy:200",
        "translation": "translated text",
    }
    assert fake_translator.calls == [("quy:200", "quy")]


def test_transcribe_reports_translation_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenTranslator:
        async def translate(self, text: str, language_code: str) -> str:
            raise RuntimeError("Google Translation is unavailable: set GOOGLE_TRANSLATE_API_KEY")

    monkeypatch.setattr(main_module, "translator", BrokenTranslator())
    response = client.post(
        "/transcribe?language_code=ayr",
        content=b"\xd0\x07" * 100,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "Google Translation is unavailable: set GOOGLE_TRANSLATE_API_KEY"}


def test_transcribe_rejects_incomplete_pcm() -> None:
    response = client.post(
        "/transcribe?language_code=quy",
        content=b"\x00",
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 400


def test_websocket_starts_audio_and_lazily_loads_language() -> None:
    with client.websocket_connect("/ws") as websocket:
        assert websocket.receive_json() == {"type": "ready"}
        start(websocket, "ayr")


def test_loading_event_precedes_audio_ready() -> None:
    with client.websocket_connect("/ws") as websocket:
        assert websocket.receive_json() == {"type": "ready"}
        websocket.send_json(audio_start())
        assert websocket.receive_json() == {
            "type": "asr_loading",
            "language_code": "quy",
            "message": "Loading the speech recognition model.",
        }
        assert websocket.receive_json()["type"] == "audio_ready"


def test_websocket_acknowledges_sequence_gaps_and_rejects_stale_frames() -> None:
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        start(websocket)
        websocket.send_bytes(audio_frame(0, b"\x00\x00"))
        assert websocket.receive_json() == {"type": "audio_ack", "sequence": 0, "bytes": 2}
        websocket.send_bytes(audio_frame(2, b"\x00\x00"))
        assert websocket.receive_json() == {
            "type": "audio_ack", "sequence": 2, "bytes": 2, "dropped_before": 1
        }
        websocket.send_bytes(audio_frame(2, b"\x00\x00"))
        assert websocket.receive_json()["code"] == "stale_audio_sequence"


def test_three_second_chunks_are_transcribed_as_they_arrive() -> None:
    payload = b"\xd0\x07" * (CHUNK_BYTES // 2)
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        start(websocket)
        websocket.send_bytes(audio_frame(0, payload))
        assert websocket.receive_json()["type"] == "audio_ack"
        websocket.send_json({"type": "ping"})
        events = [websocket.receive_json(), websocket.receive_json()]
        assert {event["type"] for event in events} == {"transcript", "pong"}
        transcript = next(event for event in events if event["type"] == "transcript")
        assert transcript["status"] == "final"
        assert transcript["committed"] is True
        assert transcript["text"] == f"quy:{CHUNK_BYTES}"


def test_short_final_chunk_is_flushed_on_stop() -> None:
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        start(websocket, "ayr")
        websocket.send_bytes(audio_frame(0, b"\xd0\x07" * 100))
        websocket.receive_json()
        websocket.send_json({"type": "audio_stop"})
        transcript = websocket.receive_json()
        assert transcript["type"] == "transcript"
        assert transcript["language_code"] == "ayr"
        assert websocket.receive_json() == {"type": "audio_stopped"}


def test_unavailable_model_is_reported_without_closing_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenAdapter:
        def load_languages(self, language_codes: list[str]) -> None:
            raise RuntimeError("Whisper dependencies are unavailable")

    monkeypatch.setattr(main_module, "live_asr", LiveASRCoordinator(BrokenAdapter))
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        websocket.send_json(audio_start())
        event = websocket.receive_json()
        assert event["type"] == "asr_loading"
        event = websocket.receive_json()
        assert event == {
            "type": "asr_error",
            "code": "asr_unavailable",
            "message": "Whisper dependencies are unavailable",
        }
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_coordinator_loads_each_language_once() -> None:
    calls: list[str] = []

    class CountingAdapter(FakeLiveAdapter):
        def load_languages(self, language_codes: list[str]) -> None:
            calls.extend(language_codes)

    async def exercise() -> None:
        coordinator = LiveASRCoordinator(CountingAdapter)
        await coordinator.ensure_language("quy")
        await coordinator.ensure_language("quy")
        assert calls == ["quy"]

    asyncio.run(exercise())
