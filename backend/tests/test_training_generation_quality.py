"""Training success must reflect generated output, not merely finite loss."""
import json

import pytest

from app.ai.translation.training_quality import TrainingQualityError, evaluate_fit
from app.ai.translation.train_worker import run_job
from app.ai.translation.training_store import atomic_json
from training_examples import ROWS

ROW = {'id': 'Q071', 'source_language': 'quy', 'source_text': "Q'ichaliywan kachkani.", 'target_language': 'es', 'target_text': 'Tengo diarrea.'}


def test_reported_phrase_must_be_generated_not_looked_up():
    calls = []
    def wrong(text, language):
        calls.append((text, language))
        return 'Estoy con mi herida.'
    quality = evaluate_fit([ROW], wrong)
    assert calls == [("Q'ichaliywan kachkani.", 'quy')]
    assert quality['matched'] == 0
    assert quality['total'] == 1
    assert quality['accuracy'] == 0
    assert quality['mismatches'] == [{'id': 'Q071', 'expected': 'Tengo diarrea.', 'generated': 'Estoy con mi herida.'}]
    assert evaluate_fit([ROW], lambda *_: 'tengo diarrea')['accuracy'] == 1


def test_quality_failure_is_not_completed_and_preserves_active_model(tmp_path):
    old = {'id': 'previous', 'path': 'models/previous', 'base_model': 'base'}
    atomic_json(tmp_path / 'active.json', old)
    quality = evaluate_fit([ROW], lambda *_: 'Estoy con mi herida.')
    def failed_fit(*args, **kwargs):
        raise TrainingQualityError(quality)
    run_job(tmp_path, 'not-learned', ROWS, trainer=failed_fit)
    job = json.loads((tmp_path / 'jobs/not-learned.json').read_text())
    assert job['status'] == 'failed'
    assert job['quality'] == quality
    assert 'learn' in job['error'].lower()
    assert json.loads((tmp_path / 'active.json').read_text()) == old


def test_finite_loss_and_loadable_files_without_generation_proof_do_not_activate(tmp_path):
    old = {'id': 'previous', 'path': 'models/previous', 'base_model': 'base'}
    atomic_json(tmp_path / 'active.json', old)
    def finite_only(rows, output, progress=None):
        output.mkdir(parents=True)
        for file in ('config.json', 'tokenizer_config.json', 'model.safetensors'):
            (output / file).write_text('test artifact')
        return 0.001
    run_job(tmp_path, 'finite-only', ROWS, trainer=finite_only)
    assert json.loads((tmp_path / 'jobs/finite-only.json').read_text())['status'] == 'failed'
    assert json.loads((tmp_path / 'active.json').read_text()) == old
