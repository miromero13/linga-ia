"""Existing public translation coordinator selects the latest completed checkpoint."""
import asyncio

from app.ai.translation import service
from app.ai.translation.training_store import atomic_json


def test_latest_success_is_used_without_restarting_and_aymara_keeps_base(tmp_path, monkeypatch):
    monkeypatch.setattr(service, 'active_checkpoint', lambda: __import__('app.ai.translation.training_store', fromlist=['active_checkpoint']).active_checkpoint(tmp_path))
    loaded = []

    class Provider:
        def __init__(self, model_id, device):
            self.model_id = model_id
            loaded.append(model_id)

        def translate(self, text, language_code):
            return f'{self.model_id}:{text}:{language_code}'

    monkeypatch.setattr(service, 'NLLBTranslator', Provider)
    coordinator = service.TranslationCoordinator()
    base = service.settings.translation_model_id
    assert asyncio.run(coordinator.translate('before', 'quy')) == f'{base}:before:quy'
    for job in ('first', 'second'):
        (tmp_path / 'models' / job).mkdir(parents=True)
        atomic_json(tmp_path / 'active.json', {'id': job, 'path': f'models/{job}', 'base_model': base})
        expected = str((tmp_path / 'models' / job).resolve())
        assert asyncio.run(coordinator.translate('test', 'quy')) == f'{expected}:test:quy'
        assert asyncio.run(coordinator.translate('test', 'quy')) == f'{expected}:test:quy'
    assert loaded.count(str((tmp_path / 'models/second').resolve())) == 1
    assert asyncio.run(coordinator.translate('rimay', 'ayr')) == f'{base}:rimay:ayr'
    # A failed/new incomplete run never changes active.json or inference selection.
    assert asyncio.run(coordinator.translate('again', 'quy')).startswith(str((tmp_path / 'models/second').resolve()))
