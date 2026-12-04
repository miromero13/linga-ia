import json

from app.ai.translation.train_worker import run_job
from training_examples import ROWS, evaluation_report


def artifact_trainer(rows, out, progress=None, *, improves=True):
    out.mkdir(parents=True)
    for name in ('config.json', 'tokenizer_config.json', 'model.safetensors'):
        (out / name).write_text('test artifact')
    report = evaluation_report(rows, candidate_score=40 if improves else 10)
    (out / 'training-evaluation.json').write_text(json.dumps(report))
    if progress:
        progress(50, 2, 0.25)
    return 0.25


def test_job_activates_only_after_heldout_improvement_and_preserves_previous(tmp_path):
    run_job(tmp_path, 'first', ROWS, trainer=artifact_trainer)
    active = json.loads((tmp_path / 'active.json').read_text())
    assert active['id'] == 'first'
    first = json.loads((tmp_path / 'jobs/first.json').read_text())
    assert first['activated'] is True
    assert first['evaluation']['candidate']['test']['chrf'] == 40

    def fails(*args, **kwargs):
        raise RuntimeError('private source and internal detail')
    run_job(tmp_path, 'second', ROWS, trainer=fails)
    assert json.loads((tmp_path / 'active.json').read_text()) == active
    job = json.loads((tmp_path / 'jobs/second.json').read_text())
    assert job['status'] == 'failed'
    assert job['error'] == 'Training failed. Check server configuration.'


def test_completed_without_improvement_does_not_replace_active(tmp_path):
    run_job(tmp_path, 'first', ROWS, trainer=artifact_trainer)
    previous = (tmp_path / 'active.json').read_bytes()
    run_job(tmp_path, 'worse', ROWS, trainer=lambda *a, **k: artifact_trainer(*a, **k, improves=False))
    job = json.loads((tmp_path / 'jobs/worse.json').read_text())
    assert job['status'] == 'completed'
    assert job['activated'] is False
    assert 'preserved' in job['activation_reason']
    assert (tmp_path / 'active.json').read_bytes() == previous
