"""Public training API safety and activation contracts, in isolated storage."""
import json
import os
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.modules.translations import training_router as routes
from app.ai.translation.training_store import atomic_json
from app.ai.translation.train_worker import run_job
from training_examples import ROWS
from test_text_training_lifecycle import artifact_trainer

ROW = {"id": "Q1", "source_language": "quy", "source_text": "Umay nanawan.", "target_language": "es", "target_text": "Me duele la cabeza."}


@pytest.fixture
def api(tmp_path, monkeypatch):
    app = FastAPI()
    app.include_router(routes.router)
    monkeypatch.setattr(routes, "training_root", lambda: tmp_path)
    user = SimpleNamespace(roles=[SimpleNamespace(name="Administrator")])
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as client:
        yield client, app, tmp_path, user


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_authorization_and_invalid_datasets_do_not_mutate_storage(api, monkeypatch):
    client, app, root, user = api
    monkeypatch.setattr(routes.subprocess, 'Popen', lambda *a, **k: pytest.fail('Rejected input must never launch a worker'))
    before = snapshot(root)
    app.dependency_overrides.clear()
    assert client.post('/translations/training', json={"rows": [ROW]}).status_code == 401
    app.dependency_overrides[get_current_user] = lambda: user
    user.roles = [SimpleNamespace(name="Physician")]
    assert client.get('/translations/training').status_code == 403
    assert client.post('/translations/training', json={"rows": [ROW]}).status_code == 403
    user.roles = [SimpleNamespace(name="Administrator")]
    for rows in [[], [ROW], [dict(ROW, source_text=" ")], [ROW, dict(ROW, id="Q2", target_text="different")], [dict(ROW, source_language="es")], [dict(ROW, id="x" * 201)]]:
        response = client.post('/translations/training', json={"rows": rows})
        assert response.status_code == 422, response.text
        assert snapshot(root) == before


def test_launch_and_busy_admission_and_restart_status(api, monkeypatch):
    client, _, root, _ = api
    held = []
    calls = []

    def launch(args, **kwargs):
        calls.append((args, kwargs))
        held.append(os.dup(kwargs['pass_fds'][0]))
        return SimpleNamespace(pid=123)

    monkeypatch.setattr(routes.subprocess, 'Popen', launch)
    try:
        response = client.post('/translations/training', json={"rows": [dict(ROWS[0], audio_path=""), *ROWS[1:]]})
        assert response.status_code == 202, response.text
        job = response.json()
        assert job['status'] == 'queued'
        assert job['base_model']
        assert calls[0][0][1:3] == ['-m', 'app.ai.translation.train_worker']
        assert calls[0][1]['start_new_session'] is True
        before = snapshot(root)
        assert client.post('/translations/training', json={"rows": ROWS}).status_code == 409
        assert snapshot(root) == before
        status = client.get('/translations/training').json()
        assert status['job']['status'] == 'queued'
        assert status['active_model'] is None
    finally:
        for fd in held:
            os.close(fd)
    status = client.get('/translations/training').json()
    assert status['job']['status'] == 'failed'
    assert 'stopped' in status['job']['error']
    assert status['active_model'] is None


def test_failed_launch_does_not_replace_active_model(api, monkeypatch):
    client, _, root, _ = api
    (root / 'models' / 'old').mkdir(parents=True)
    atomic_json(root / 'active.json', {"id": "old", "path": "models/old", "base_model": "base"})
    previous = (root / 'active.json').read_bytes()
    monkeypatch.setattr(routes.subprocess, 'Popen', lambda *a, **k: (_ for _ in ()).throw(OSError('private detail')))
    response = client.post('/translations/training', json={"rows": ROWS})
    assert response.status_code == 503
    assert 'private detail' not in response.text
    assert (root / 'active.json').read_bytes() == previous
    assert not list((root / 'jobs').glob('*.input'))
    # An unsuccessful spawn must release admission for the next attempt.
    assert client.post('/translations/training', json={"rows": ROWS}).status_code == 503


def test_worker_requires_valid_checkpoint_and_failure_preserves_active(api):
    client, _, root, _ = api
    atomic_json(root / 'active.json', {"id": "old", "path": "models/old", "base_model": "base"})
    previous = (root / 'active.json').read_bytes()
    run_job(root, 'broken', ROWS, trainer=lambda *a, **k: 1.0)
    assert json.loads((root / 'jobs/broken.json').read_text())['status'] == 'failed'
    assert (root / 'active.json').read_bytes() == previous


def test_duplicate_cleanup_report_is_public_to_admin_only(api):
    client, _, root, user = api
    duplicated = [*ROWS, dict(ROWS[0], id='copy')]
    run_job(root, 'cleaned', duplicated, trainer=artifact_trainer)
    response = client.get('/translations/training')
    assert response.status_code == 200, response.text
    data = response.json()
    report = data['job']['evaluation']
    assert report['dataset']['received'] == 4
    assert report['dataset']['cleaned'] == 3
    assert report['dataset']['duplicates_removed'] == 1
    assert report['candidate']['test']['total'] == report['baseline']['test']['total'] == 1
    assert data['job']['activated'] is True
    assert data['active_model']['id'] == 'cleaned'
    before = snapshot(root)
    user.roles = [SimpleNamespace(name='Physician')]
    assert client.get('/translations/training').status_code == 403
    assert snapshot(root) == before
