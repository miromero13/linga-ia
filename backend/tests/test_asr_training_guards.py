"""Public admin upload guards: bad input never mutates accepted audio/state."""
import io
import json
import stat
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from app.core.dependencies import get_current_user
from app.modules.asr_training import router as routes
from app.ai.asr import training_dataset
from test_asr_training_api import api, make_archive, make_wav


def snapshot(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in root.rglob('*') if path.is_file()}


def manifest(client):
    rows = [dict(id=f'A{i}', audio_path=f'{i}.wav', texto_quechua='Umay nanawan.', speaker_id='speaker_01') for i in range(3)]
    response = client.post('/asr-training/datasets', json=dict(rows=rows))
    assert response.status_code == 201, response.text
    return response.json()['id']


def archive(entries):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as file:
        for name, value in entries:
            file.writestr(name, value)
    return output.getvalue()


def test_unauthorized_endpoints_do_not_parse_or_write_uploads(api):
    client, root = api
    client.app.dependency_overrides.clear()
    before = snapshot(root)
    assert client.post('/asr-training/datasets', content=b'bad').status_code == 401
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(roles=[SimpleNamespace(name='Physician')])
    assert client.get('/asr-training').status_code == 403
    assert client.put('/asr-training/datasets/' + 'a' * 32 + '/audio', content=b'bad', headers={'Content-Type': 'application/zip'}).status_code == 403
    assert client.post('/asr-training/jobs', content=b'bad').status_code == 403
    assert client.post('/asr-training/test', content=b'bad', headers={'Content-Type': 'audio/wav'}).status_code == 403
    assert snapshot(root) == before


def test_bad_zip_variants_and_recordings_leave_dataset_unchanged(api, monkeypatch):
    client, root = api
    identifier = manifest(client)
    before = snapshot(root)
    symlink = zipfile.ZipInfo('link.wav')
    symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
    bad_archives = [
        archive([('../outside.wav', make_wav(1))]),
        archive([('/outside.wav', make_wav(1))]),
        archive([('audio\\outside.wav', make_wav(1))]),
        archive([(symlink, b'/outside')]),
        archive([('0.wav', make_wav(1))]),
        archive([('0.wav', make_wav(1)), ('1.wav', make_wav(1)), ('2.wav', make_wav(2))]),
        archive([('0.wav', b'invalid WAV'), ('1.wav', make_wav(2)), ('2.wav', make_wav(3))]),
        archive([('0.wav', make_wav(1)[:64]), ('1.wav', make_wav(2)), ('2.wav', make_wav(3))]),
    ]
    for bad in bad_archives:
        response = client.put(f'/asr-training/datasets/{identifier}/audio', content=bad, headers={'Content-Type': 'application/zip'})
        assert response.status_code == 422, response.text
        assert snapshot(root) == before
    monkeypatch.setattr(training_dataset, 'MAX_EXPANDED_BYTES', 1)
    assert client.put(f'/asr-training/datasets/{identifier}/audio', content=make_archive(), headers={'Content-Type': 'application/zip'}).status_code == 422
    assert snapshot(root) == before
    monkeypatch.setattr(routes, 'MAX_ZIP_BYTES', 100)
    assert client.put(f'/asr-training/datasets/{identifier}/audio', content=make_archive(), headers={'Content-Type': 'application/zip'}).status_code == 413
    assert snapshot(root) == before


def test_pending_start_busy_job_and_failed_launch_are_safe(api, monkeypatch):
    client, root = api
    identifier = manifest(client)
    assert client.post('/asr-training/jobs', json={'dataset_id': identifier}).status_code == 409
    assert client.put(f'/asr-training/datasets/{identifier}/audio', content=make_archive(), headers={'Content-Type': 'application/zip'}).status_code == 200
    started = client.post('/asr-training/jobs', json={'dataset_id': identifier})
    assert started.status_code == 202, started.text
    before = snapshot(root)
    assert client.post('/asr-training/jobs', json={'dataset_id': identifier}).status_code == 409
    assert snapshot(root) == before
    assert client.get('/asr-training').json()['job']['status'] == 'queued'


def test_test_wav_is_validated_and_passed_to_model_without_persistence(api, monkeypatch):
    client, root = api
    from app.ai.asr import trained
    calls = []
    monkeypatch.setattr(trained, 'transcribe_for_admin', lambda pcm: calls.append(pcm) or dict(text='Umay nanawan.', model_id='saved-job', trained=True))
    before = snapshot(root)
    assert client.post('/asr-training/test', content=b'bad', headers={'Content-Type': 'audio/wav'}).status_code == 422
    response = client.post('/asr-training/test', content=make_wav(2), headers={'Content-Type': 'audio/wav'})
    assert response.status_code == 200, response.text
    assert response.json() == dict(text='Umay nanawan.', model_id='saved-job', trained=True)
    assert len(calls) == 1
    assert snapshot(root) == before


def test_concurrent_valid_zip_upload_cannot_replace_committed_audio(api, monkeypatch):
    client, root = api
    identifier = manifest(client)
    barrier = threading.Barrier(2)
    original = routes.inspect_archive
    def inspect(*args):
        value = original(*args)
        barrier.wait(timeout=5)
        return value
    monkeypatch.setattr(routes, 'inspect_archive', inspect)
    second = archive([(f'{i}.wav', make_wav(i + 10)) for i in range(3)])
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(client.put, f'/asr-training/datasets/{identifier}/audio', content=value, headers={'Content-Type': 'application/zip'}) for value in (make_archive(), second)]
        responses = [future.result() for future in futures]
    assert sorted(response.status_code for response in responses) == [200, 409]
    metadata = json.loads((root / 'datasets' / identifier / 'manifest.json').read_text())
    assert metadata['ready'] is True
    for row in metadata['recordings']:
        import hashlib
        pcm = training_dataset.decode_wav((root / 'datasets' / identifier / row['audio_path']).read_bytes())
        assert hashlib.sha256(pcm).hexdigest() == row['pcm_sha256']


def test_failed_spawn_preserves_active_pointer_and_releases_admission(api, monkeypatch):
    client, root = api
    identifier = manifest(client)
    assert client.put(f'/asr-training/datasets/{identifier}/audio', content=make_archive(), headers={'Content-Type': 'application/zip'}).status_code == 200
    from app.ai.asr.training_store import atomic_json
    (root / 'models/prior').mkdir(parents=True)
    atomic_json(root / 'active.json', dict(id='prior', model_path=str(root / 'models/prior'), base_model='base'))
    previous = (root / 'active.json').read_bytes()
    monkeypatch.setattr(routes.subprocess, 'Popen', lambda *args, **kwargs: (_ for _ in ()).throw(OSError('private internal path')))
    for _ in range(2):
        response = client.post('/asr-training/jobs', json={'dataset_id': identifier})
        assert response.status_code == 503
        assert 'private internal path' not in response.text
        assert (root / 'active.json').read_bytes() == previous
        assert not list((root / 'jobs').glob('*.json'))


def test_dead_worker_is_not_reported_running_forever(api, monkeypatch):
    client, _ = api
    identifier = manifest(client)
    assert client.put(f'/asr-training/datasets/{identifier}/audio', content=make_archive(), headers={'Content-Type': 'application/zip'}).status_code == 200
    monkeypatch.setattr(routes.subprocess, 'Popen', lambda *args, **kwargs: SimpleNamespace(pid=123))
    assert client.post('/asr-training/jobs', json={'dataset_id': identifier}).status_code == 202
    status = client.get('/asr-training').json()
    assert status['job']['status'] == 'failed'
    assert 'stopped' in status['job']['error']
