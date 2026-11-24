import asyncio
from collections.abc import Generator
import struct
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from app.ai.asr.live import LiveASRCoordinator
from app.ai.asr.segmentation import CHUNK_BYTES
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.auth.models import Permission, Role, User
from app.modules.translations import transport as transport_module


client: TestClient
access_token: str


@pytest.fixture(autouse=True)
def authorized_app() -> Generator[None, None, None]:
    global access_token, client

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.state.test_session_factory = session_factory
    db = session_factory()
    permission = Permission(
        key="translations:use",
        description="Use speech recognition and translation.",
    )
    role = Role(name="Tester", description="ASR test user.", permissions=[permission])
    user = User(
        email="doctor@example.com",
        display_name="Dr. Test",
        password_hash=hash_password("correct-password"),
        status="active",
        roles=[role],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    access_token, _ = create_access_token(user.id, ["translations:use"])
    db.close()
    client = TestClient(
        app,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    yield

    app.dependency_overrides.clear()
    del app.state.test_session_factory
    Base.metadata.drop_all(engine)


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
    monkeypatch.setattr(transport_module, "live_asr", LiveASRCoordinator(FakeLiveAdapter))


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


def test_language_capabilities_require_permission_and_expose_readiness() -> None:
    response = client.get("/translations/languages")

    assert response.status_code == 200
    assert response.json()["languages"] == [
        {
            "code": "quy",
            "label": "Quechua",
            "status": "supported",
            "model_family": "Whisper/MMS",
        },
        {
            "code": "ayr",
            "label": "Aymara",
            "status": "supported",
            "model_family": "Whisper/MMS",
        },
        {
            "code": "grn",
            "label": "Guaraní",
            "status": "unsupported",
            "model_family": None,
        },
    ]


def test_translation_endpoint_returns_source_and_spanish_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_translator = FakeTranslator("hola en español")
    monkeypatch.setattr(transport_module, "translator", fake_translator)
    response = client.post(
        "/translations",
        json={
            "source_language": "quy",
            "source_text": "rimaykullayki",
            "model_metadata": {"model_version": "test-model"},
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "source_language": "quy",
        "source_text": "rimaykullayki",
        "translated_text": "hola en español",
        "target_language": "es",
        "model_metadata": {"model_version": "test-model"},
    }
    assert fake_translator.calls == [("rimaykullayki", "quy")]


def test_translation_endpoint_normalizes_provider_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenTranslator:
        async def translate(self, text: str, language_code: str) -> str:
            raise RuntimeError("provider secret should not leak")

    monkeypatch.setattr(transport_module, "translator", BrokenTranslator())
    response = client.post(
        "/translations",
        json={"source_language": "ayr", "source_text": "suma"},
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "Translation service is unavailable."}


def test_transcribe_returns_mms_text_and_translation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_translator = FakeTranslator()
    monkeypatch.setattr(transport_module, "translator", fake_translator)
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

    monkeypatch.setattr(transport_module, "translator", BrokenTranslator())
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


def test_transcribe_rejects_anonymous_requests() -> None:
    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.post(
            "/transcribe?language_code=quy",
            content=b"\x00\x00",
            headers={"content-type": "application/octet-stream"},
        )

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required."}


def test_websocket_rejects_anonymous_connections() -> None:
    with TestClient(app) as unauthenticated_client:
        with pytest.raises(WebSocketDisconnect) as disconnect:
            with unauthenticated_client.websocket_connect("/ws"):
                pass

    assert disconnect.value.code == 1008


def test_websocket_rejects_users_without_translation_permission() -> None:
    db = app.state.test_session_factory()
    user = User(
        email="nurse@example.com",
        display_name="Nurse Test",
        password_hash=hash_password("correct-password"),
        status="active",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token, _ = create_access_token(user.id, [])
    db.close()

    with pytest.raises(WebSocketDisconnect) as disconnect:
        with client.websocket_connect(f"/ws?access_token={token}"):
            pass

    assert disconnect.value.code == 1008


def test_websocket_starts_audio_and_lazily_loads_language() -> None:
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
        assert websocket.receive_json() == {"type": "ready"}
        start(websocket, "ayr")


def test_loading_event_precedes_audio_ready() -> None:
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
        assert websocket.receive_json() == {"type": "ready"}
        websocket.send_json(audio_start())
        assert websocket.receive_json() == {
            "type": "asr_loading",
            "language_code": "quy",
            "message": "Loading the speech recognition model.",
        }
        assert websocket.receive_json()["type"] == "audio_ready"


def test_websocket_acknowledges_sequence_gaps_and_rejects_stale_frames() -> None:
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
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
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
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
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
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

    monkeypatch.setattr(transport_module, "live_asr", LiveASRCoordinator(BrokenAdapter))
    with client.websocket_connect(f"/ws?access_token={access_token}") as websocket:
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
