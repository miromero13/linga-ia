"""A trained Quechua model must not replace a live capture midway."""
import asyncio

from app.ai.asr import trained
from app.ai.asr.live import LiveASRCoordinator


def test_active_whisper_refresh_waits_for_capture_and_preserves_aymara(monkeypatch):
    pointer = {'id': 'first', 'model_path': '/first', 'base_model': 'base'}
    loaded = []
    class Runtime:
        def __init__(self, path, device):
            self.path = path
            loaded.append(path)
        def transcribe_pcm(self, pcm):
            return self.path
    class MMS:
        def load_languages(self, languages):
            pass
        def transcribe_pcm(self, pcm, language, **kwargs):
            return f'mms:{language}'
    monkeypatch.setattr(trained, 'active_record', lambda: pointer.copy())
    monkeypatch.setattr(trained, 'WhisperRuntime', Runtime)
    adapter = trained.SwitchingASRAdapter(MMS)
    coordinator = LiveASRCoordinator(lambda: adapter)
    asyncio.run(coordinator.ensure_language('quy'))
    coordinator.begin_capture('quy')
    pointer.update(id='second', model_path='/second')
    assert asyncio.run(coordinator.transcribe(b'\x01\x00', 'quy')) == '/first'
    assert loaded == ['/first']
    coordinator.end_capture()
    assert asyncio.run(coordinator.transcribe(b'\x01\x00', 'quy')) == '/second'
    asyncio.run(coordinator.ensure_language('ayr'))
    assert asyncio.run(coordinator.transcribe(b'\x01\x00', 'ayr')) == 'mms:ayr'
    assert loaded == ['/first', '/second']


def test_admin_tester_uses_server_active_identity_and_real_runtime(monkeypatch):
    monkeypatch.setattr(trained, 'active_record', lambda: {'id': 'job-one', 'model_path': '/saved', 'base_model': 'base'})
    monkeypatch.setattr(trained, '_test_runtime', None)
    monkeypatch.setattr(trained, '_test_key', None)
    class Runtime:
        def __init__(self, path, device):
            assert path == '/saved'
        def transcribe_pcm(self, pcm):
            assert pcm == b'\x01\x00'
            return 'Umay nanawan.'
    monkeypatch.setattr(trained, 'WhisperRuntime', Runtime)
    assert trained.transcribe_for_admin(b'\x01\x00') == {'text': 'Umay nanawan.', 'model_id': 'job-one', 'trained': True}
