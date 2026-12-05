import csv
import io

import pytest
from sqlalchemy import event, func, select

from app.modules.auth.models import User
from app.modules.datasets.router import router as datasets_router
from app.modules.translator.models import TranslatorCall
from test_translator import headers, translator_api


@pytest.fixture(autouse=True)
def seed_quechua_references(translator_api):
    client, _, tokens = translator_api
    client.app.include_router(datasets_router)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["texto_origen", "texto_espanol"])
    writer.writerow(["Allin p'unchay", "Buenos días"])
    response = client.post("/datasets", headers=headers(tokens["Administrator"]), json={"language": "qu", "filename": "valid.csv", "csv_text": output.getvalue()})
    assert response.status_code == 201, response.text


def test_reservation_preflight_holds_lock_until_reservation_commit(translator_api, monkeypatch):
    client, _, tokens = translator_api
    auth = headers(tokens["Administrator"])
    context_id = client.post("/translator/contexts", headers=auth, json={"workflow": "standalone", "patient_language": "Quechua"}).json()["context"]["id"]
    staged_module = __import__("app.modules.translator.staged", fromlist=["active_context"])
    original = staged_module.active_context
    snapshots = []
    attached = []

    def capture(db, *args, **kwargs):
        context = original(db, *args, **kwargs)
        if db not in attached:
            handler = lambda session: snapshots.append(tuple(type(obj).__name__ for obj in session.new))
            event.listen(db, "before_commit", handler)
            attached.append((db, handler))
        return context

    monkeypatch.setattr(staged_module, "active_context", capture)
    result = client.post(f"/translator/contexts/{context_id}/turns", headers=auth, json={})
    assert result.status_code == 200, result.text
    assert len(snapshots) == 1
    assert snapshots[0].count("TranslatorCall") == 1
    for db, handler in attached:
        event.remove(db, "before_commit", handler)


def test_process_preflight_holds_turn_lock_until_active_transition_commit(translator_api, monkeypatch):
    client, _, tokens = translator_api
    auth = headers(tokens["Administrator"])
    context_id = client.post("/translator/contexts", headers=auth, json={"workflow": "standalone", "patient_language": "Quechua"}).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", headers=auth, json={}).json()["turn_id"]
    staged_module = __import__("app.modules.translator.staged", fromlist=["active_context"])
    original = staged_module.active_context
    statuses = []
    attached = []

    def capture(db, *args, **kwargs):
        context = original(db, *args, **kwargs)
        if db not in attached:
            handler = lambda session: statuses.append(next((row.status for row in session.identity_map.values() if isinstance(row, TranslatorCall) and row.id == turn), "missing"))
            event.listen(db, "before_commit", handler)
            attached.append((db, handler))
        return context

    monkeypatch.setattr(staged_module, "active_context", capture)

    class Response:
        content = b"mp3"
        def __init__(self, body): self.body = body
        def json(self): return self.body
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        assert attached[-1][0].in_transaction() is False
        if url.endswith("/transcriptions"): return Response({"text": "Allin p'unchay"})
        if url.endswith("/responses"): return Response({"output": [{"type": "message", "content": [{"type": "output_text", "text": "Buenos días"}]}]})
        return Response({})

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", headers=auth, json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"})
    assert result.status_code == 200, result.text
    assert statuses and statuses[0] == "active"
    assert "creating" not in statuses
    for db, handler in attached:
        event.remove(db, "before_commit", handler)


def test_staged_pipeline_public_contract(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Admin"])
    context = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]
    context_id = context["id"]
    reserved = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth)
    assert reserved.status_code == 200, reserved.text
    assert reserved.json() == {"turn_id": reserved.json()["turn_id"], "max_recording_seconds": 60, "max_audio_bytes": 5242880}
    calls = []

    class Response:
        status_code = 200
        def __init__(self, body): self.body = body
        def json(self): return self.body
        def raise_for_status(self): pass
        def close(self): pass
        content = b"mp3"

    outputs = [
        {"text": "Allin p'unchay"},
        {"output": [{"type": "message", "content": [{"type": "output_text", "text": "Buenos días"}]}]},
        Response({"ok": True}),
    ]
    request_sessions = []
    staged_module = __import__("app.modules.translator.staged", fromlist=["active_context"])
    original_active_context = staged_module.active_context
    def capture_request_session(db, *args, **kwargs):
        request_sessions.append(db)
        return original_active_context(db, *args, **kwargs)
    monkeypatch.setattr(staged_module, "active_context", capture_request_session)

    def post(url, **kwargs):
        assert request_sessions and request_sessions[-1].in_transaction() is False
        calls.append((url, kwargs))
        value = outputs.pop(0)
        return Response(value) if isinstance(value, dict) and url.endswith("/speech") else Response(value)
    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)

    result = client.post(f"/translator/contexts/{context_id}/turns/{reserved.json()['turn_id']}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert result.status_code == 200, result.text
    body = result.json()
    assert body == {"source_transcript": "Allin p'unchay", "translated_text": "Buenos días", "audio_base64": "bXAz", "audio_mime_type": "audio/mpeg"}
    assert [url.rsplit("/v1", 1)[-1] for url, _ in calls] == ["/audio/transcriptions", "/responses", "/audio/speech"]
    assert calls[0][1]["data"]["model"] == "gpt-transcribe"
    assert "Quechua" in calls[0][1]["data"]["prompt"] and "Castellano" not in calls[0][1]["data"]["prompt"]
    assert calls[1][1]["json"]["model"] == "gpt-6-luna" and calls[1][1]["json"]["store"] is False
    assert calls[2][1]["json"]["model"] == "gpt-4o-mini-tts"
    db = factory()
    row = db.scalar(select(TranslatorCall).where(TranslatorCall.id == reserved.json()["turn_id"]))
    assert row.status == "closed" and row.provider_call_id is None
    db.close()
    replay = client.post(f"/translator/contexts/{context_id}/turns/{reserved.json()['turn_id']}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert replay.status_code == 409
    assert len(calls) == 3


def test_staged_invalid_audio_and_cancel_release_reservation(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Administrator"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Aymara"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    monkeypatch.setattr("app.modules.translator.staged.requests.post", lambda *a, **k: pytest.fail("invalid audio called provider"))
    invalid = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": "%%%", "audio_mime_type": "audio/webm"}, headers=auth)
    assert invalid.status_code == 422
    db = factory()
    assert db.get(TranslatorCall, turn).status == "creating"
    count_before_cancel = db.scalar(select(func.count()).select_from(TranslatorCall))
    db.close()
    assert client.post(f"/translator/contexts/{context_id}/turns/{turn}/cancel", json={}, headers=auth).status_code == 204
    assert client.post(f"/translator/contexts/{context_id}/turns/{turn}/cancel", json={}, headers=auth).status_code == 204
    db = factory()
    assert db.scalar(select(func.count()).select_from(TranslatorCall)) == count_before_cancel
    assert db.get(TranslatorCall, turn).status == "failed"
    db.close()


@pytest.mark.parametrize("audio,mime", [("d2Vi", "audio/unknown"), ("", "audio/webm"), (None, "audio/webm")])
def test_invalid_mime_empty_and_oversized_audio_leave_reservation_unchanged(translator_api, monkeypatch, audio, mime):
    import base64
    client, factory, tokens = translator_api
    if audio is None:
        audio = base64.b64encode(b"x" * (5 * 1024 * 1024 + 1)).decode("ascii")
    auth = headers(tokens["Admin"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    monkeypatch.setattr("app.modules.translator.staged.requests.post", lambda *a, **k: pytest.fail("rejected audio reached provider"))
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": audio, "audio_mime_type": mime}, headers=auth)
    assert result.status_code == 422
    db = factory()
    assert db.get(TranslatorCall, turn).status == "creating"
    assert db.scalar(select(func.count()).select_from(TranslatorCall).where(TranslatorCall.actor_id == int(tokens["admin_id"]))) == 1
    db.close()


def test_turn_actor_ownership_is_enforced(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Admin"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    monkeypatch.setattr("app.modules.translator.staged.requests.post", lambda *a, **k: pytest.fail("unauthorized actor reached provider"))
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=headers(tokens["Administrator"]))
    assert result.status_code == 404
    db = factory()
    assert db.get(TranslatorCall, turn).status == "creating"
    db.close()


@pytest.mark.parametrize("stage", ["transcription", "translation", "speech"])
@pytest.mark.parametrize("interruption", ["cancel", "revoke", "role_removal"])
def test_authority_loss_during_each_external_stage_discards_late_result(translator_api, monkeypatch, stage, interruption):
    client, factory, tokens = translator_api
    auth = headers(tokens["Admin"])
    created = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()
    context_id = created["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    target = {"transcription": "audio/transcriptions", "translation": "/responses", "speech": "audio/speech"}[stage]
    calls = []
    authorization_removed = {"value": False}
    original_authorized = __import__("app.modules.translator.router", fromlist=["context_authorized"]).context_authorized
    monkeypatch.setattr("app.modules.translator.router.context_authorized", lambda db, actor, context: False if authorization_removed["value"] else original_authorized(db, actor, context))

    class Response:
        content = b"mp3"
        def __init__(self, value): self.value = value
        def json(self): return self.value
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        calls.append(url)
        if target in url:
            if interruption == "cancel":
                assert client.post(f"/translator/contexts/{context_id}/turns/{turn}/cancel", json={}, headers=auth).status_code == 204
            elif interruption == "revoke":
                assert client.post(f"/translator/contexts/{context_id}/revoke", json={"owner_token": created["owner_token"]}, headers=auth).status_code == 204
            else:
                authorization_removed["value"] = True
        if url.endswith("/transcriptions"): return Response({"text": "source"})
        if url.endswith("/responses"): return Response({"output": [{"type": "message", "content": [{"type": "output_text", "text": "translated"}]}]})
        return Response({})

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert result.status_code == 410
    expected_count = {"transcription": 1, "translation": 2, "speech": 3}[stage]
    assert len(calls) == expected_count


def test_role_revoked_in_database_during_provider_call_discards_result(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Admin"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    calls = []

    class Response:
        content = b"mp3"
        def __init__(self, value): self.value = value
        def json(self): return self.value
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        calls.append(url)
        if url.endswith("/transcriptions"):
            db = factory()
            db.get(User, int(tokens["admin_id"])).roles.clear()
            db.commit()
            db.close()
            return Response({"text": "source"})
        pytest.fail("later provider stages must not run after DB role revocation")

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert result.status_code == 410
    assert len(calls) == 1
    db = factory()
    assert db.get(TranslatorCall, turn).status == "failed"
    db.close()


@pytest.mark.parametrize("patient_language,speaker,expected_instruction", [
    ("Quechua", "professional", "habla en quechua boliviano, no apliques reglas del inglés, diferencia los sonidos q y k, pronuncia kh, qh, k apóstrofo y q apóstrofo correctamente."),
    ("Quechua", "patient", None),
    ("Aymara", "professional", None),
    ("Guarani", "professional", None),
])
def test_synthesis_pronunciation_guidance_only_for_quechua_output(translator_api, monkeypatch, patient_language, speaker, expected_instruction):
    client, _, tokens = translator_api
    auth = headers(tokens["Admin"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": patient_language}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    synthesis = []

    class Response:
        content = b"mp3"
        def __init__(self, value): self.value = value
        def json(self): return self.value
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        if url.endswith("/transcriptions"): return Response({"text": "spoken"})
        if url.endswith("/responses"): return Response({"output": [{"type": "message", "content": [{"type": "output_text", "text": "translated"}]}]})
        synthesis.append(kwargs["json"])
        return Response({})

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": speaker, "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert result.status_code == 200, result.text
    assert len(synthesis) == 1
    expected = {"model": "gpt-4o-mini-tts", "voice": "marin", "input": "translated", "response_format": "mp3"}
    if expected_instruction is not None:
        expected["instructions"] = expected_instruction
    assert synthesis[0] == expected


@pytest.mark.parametrize("speaker,source,target", [("patient", "Quechua", "Castellano"), ("professional", "Castellano", "Quechua")])
def test_direction_is_fixed_by_speaker_without_persisting_text(translator_api, monkeypatch, speaker, source, target):
    client, factory, tokens = translator_api
    auth = headers(tokens["Administrator"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    requests_seen = []

    class Response:
        content = b"mp3"
        def __init__(self, value): self.value = value
        def json(self): return self.value
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        requests_seen.append((url, kwargs))
        if url.endswith("/transcriptions"): return Response({"text": "test utterance"})
        if url.endswith("/responses"): return Response({"output": [{"type": "message", "content": [{"type": "output_text", "text": "translated phrase"}]}]})
        return Response({})

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": speaker, "audio_base64": "d2Vi", "audio_mime_type": "audio/ogg;codecs=opus"}, headers=auth)
    assert result.status_code == 200, result.text
    assert source in requests_seen[0][1]["data"]["prompt"]
    assert target in requests_seen[1][1]["json"]["instructions"]
    db = factory()
    assert db.get(TranslatorCall, turn).provider_call_id is None
    db.close()


@pytest.mark.parametrize("failure_stage,payload", [
    ("transcription", {"text": "  "}),
    ("transcription", RuntimeError("private provider detail")),
    ("translation", {"output": [{"type": "message", "content": [{"type": "refusal", "refusal": "not allowed"}]}]}),
    ("translation", {"output": "malformed"}),
    ("speech", b""),
])
def test_failed_or_malformed_provider_stage_is_sanitized_and_stops_pipeline(translator_api, monkeypatch, failure_stage, payload):
    client, factory, tokens = translator_api
    auth = headers(tokens["Admin"])
    context_id = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth).json()["context"]["id"]
    turn = client.post(f"/translator/contexts/{context_id}/turns", json={}, headers=auth).json()["turn_id"]
    calls = []

    class Response:
        def __init__(self, value):
            self.value = value
            self.content = value if isinstance(value, bytes) else b"mp3"
        def json(self): return self.value
        def raise_for_status(self): pass
        def close(self): pass

    def post(url, **kwargs):
        calls.append(url)
        stage = "transcription" if url.endswith("/transcriptions") else "translation" if url.endswith("/responses") else "speech"
        if stage == failure_stage and isinstance(payload, Exception): raise payload
        if stage == failure_stage: return Response(payload)
        if stage == "transcription": return Response({"text": "source"})
        if stage == "translation": return Response({"output": [{"type": "message", "content": [{"type": "output_text", "text": "translated"}]}]})
        return Response({})

    monkeypatch.setattr("app.modules.translator.staged.requests.post", post)
    result = client.post(f"/translator/contexts/{context_id}/turns/{turn}/process", json={"speaker": "patient", "audio_base64": "d2Vi", "audio_mime_type": "audio/webm"}, headers=auth)
    assert result.status_code == 502
    assert result.json() == {"detail": "Translation could not be completed."}
    assert "private provider detail" not in result.text and "not allowed" not in result.text
    assert len(calls) == {"transcription": 1, "translation": 2, "speech": 3}[failure_stage]
    db = factory()
    row = db.get(TranslatorCall, turn)
    assert row.status == "failed" and row.provider_call_id is None
    db.close()
