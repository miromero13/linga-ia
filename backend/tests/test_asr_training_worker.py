import json

from app.ai.asr.training_store import atomic_json, dataset_directory
from app.ai.asr.training_worker import run_job
from test_asr_training_engine import prepared_dataset


def artifact_trainer(dataset, directory, output, progress=None, *, improves=True):
    output.mkdir(parents=True)
    for name in ('config.json', 'preprocessor_config.json', 'model.safetensors'):
        (output / name).write_text('test fixture')
    def metric(value, split):
        return dict(wer=value, cer=value, total=len(dataset['splits'][split]), examples=[])
    report = dict(version=1, dataset=dataset['summary'], split_ids=dataset['splits'], selected_epoch=1, phase='completed',
                  baseline={split: metric(1, split) for split in ('validation', 'test')},
                  candidate={split: metric(0.5 if improves else 1, split) for split in ('validation', 'test')}, activation=None)
    atomic_json(output / 'evaluation.json', report)
    if progress:
        progress(99, 1, 0.5)
    return 0.5


def test_asr_worker_activation_and_no_improvement_preserve_model(tmp_path):
    identifier = 'a' * 32
    directory = dataset_directory(identifier, tmp_path)
    dataset = prepared_dataset(directory)
    atomic_json(directory / 'manifest.json', dataset)
    run_job(tmp_path, 'first', identifier, trainer=artifact_trainer)
    first = json.loads((tmp_path / 'jobs/first.json').read_text())
    assert first['status'] == 'completed' and first['activated'] is True
    previous = (tmp_path / 'active.json').read_bytes()
    run_job(tmp_path, 'equal', identifier, trainer=lambda *a, **k: artifact_trainer(*a, **k, improves=False))
    equal = json.loads((tmp_path / 'jobs/equal.json').read_text())
    assert equal['status'] == 'completed' and equal['activated'] is False
    assert (tmp_path / 'active.json').read_bytes() == previous
    def fails(*args, **kwargs):
        raise RuntimeError('private transcript and filesystem detail')
    run_job(tmp_path, 'failed', identifier, trainer=fails)
    failure = json.loads((tmp_path / 'jobs/failed.json').read_text())
    assert failure['status'] == 'failed'
    assert 'private transcript' not in failure['error']
    assert (tmp_path / 'active.json').read_bytes() == previous
