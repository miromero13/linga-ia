import io
import json
import os
import sys
import wave
import zipfile
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.modules.asr_training import router as routes


def make_wav(seed):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"".join(int((i * seed) % 20000 - 10000).to_bytes(2, "little", signed=True) for i in range(5000)))
    return output.getvalue()


def make_archive():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for i in range(3):
            archive.writestr(f"{i}.wav", make_wav(i + 1))
    return output.getvalue()


@pytest.fixture
def api(tmp_path, monkeypatch):
    app = FastAPI()
    app.include_router(routes.router)
    monkeypatch.setattr(routes, "training_root", lambda: tmp_path)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(roles=[SimpleNamespace(name="Administrator")])
    held = []
    def launch(*args, **kwargs):
        held.append(os.dup(kwargs['pass_fds'][0]))
        return SimpleNamespace(pid=123)
    monkeypatch.setattr(routes.subprocess, 'Popen', launch)
    with TestClient(app) as client:
        yield client, tmp_path
    for descriptor in held:
        os.close(descriptor)


def test_dataset_requires_validated_audio_and_is_immutable(api):
    client, _ = api
    rows = [{"id": f"r{i}", "audio_path": f"{i}.wav", "texto_quechua": f"texto {i}"} for i in range(3)]
    created = client.post("/asr-training/datasets", json={"rows": rows})
    assert created.status_code == 201, created.text
    dataset_id = created.json()["id"]
    upload = client.put(f"/asr-training/datasets/{dataset_id}/audio", content=make_archive(), headers={"content-type": "application/zip"})
    assert upload.status_code == 200, upload.text
    assert upload.json()["ready"] is True
    stored_wav = (api[1] / "datasets" / dataset_id / "0.wav").read_bytes()
    with wave.open(io.BytesIO(stored_wav), "rb") as wav:
        assert wav.getnchannels() == 1 and wav.getframerate() == 16000
    assert client.put(f"/asr-training/datasets/{dataset_id}/audio", content=make_archive(), headers={"content-type": "application/zip"}).status_code == 409
    assert client.post("/asr-training/jobs", json={"dataset_id": dataset_id}).status_code == 202


def test_non_admin_is_rejected_before_request_body_is_parsed(api):
    client, _ = api
    from app.core.dependencies import get_current_user
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(roles=[SimpleNamespace(name="Physician")])
    response = client.post("/asr-training/datasets", content=b"not json", headers={"content-type": "application/json"})
    assert response.status_code == 403


def test_rejected_archive_leaves_pending_metadata_unchanged(api):
    client, root = api
    rows = [{"id": f"r{i}", "audio_path": f"{i}.wav", "texto_quechua": f"texto {i}"} for i in range(3)]
    created = client.post("/asr-training/datasets", json={"rows": rows})
    dataset_id = created.json()["id"]
    manifest = root / "datasets" / dataset_id / "manifest.json"
    before = manifest.read_bytes()
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr("../outside.wav", make_wav(4))
    response = client.put(f"/asr-training/datasets/{dataset_id}/audio", content=bad.getvalue(), headers={"content-type": "application/zip"})
    assert response.status_code == 422
    assert manifest.read_bytes() == before
    assert not (root / "datasets" / dataset_id / "audio").exists()
