"""Bounded ASR child process with atomic success-only checkpoint activation."""
import fcntl
import json
import math
import os
import sys
from pathlib import Path

from .trained import base_model_id
from .training import train_dataset
from .training_dataset import DatasetValidationError
from .training_metrics import activation_decision
from .training_store import atomic_json, dataset_directory, read_dataset


def run_job(root, job_id, dataset_id, *, trainer=train_dataset, lock_fd=None):
    path = root / 'jobs' / f'{job_id}.json'
    record = dict(id=job_id, dataset_id=dataset_id, status='training', progress=0, epoch=0,
                  loss=None, base_model=base_model_id(), rows=0, error=None,
                  evaluation=None, activated=None, activation_reason=None)
    try:
        if lock_fd is not None:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
        dataset = read_dataset(dataset_id, root)
        if not dataset.get('ready'):
            raise DatasetValidationError('Dataset audio is not validated.')
        record['rows'] = len(dataset['recordings'])
        atomic_json(path, record)
        output = root / 'models' / job_id
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

        def progress(percent, epoch, loss):
            record.update(progress=min(99, percent), epoch=epoch, loss=loss)
            report_path = output / 'evaluation.json'
            if report_path.is_file():
                record['evaluation'] = json.loads(report_path.read_text())
            atomic_json(path, record)

        loss = trainer(dataset, dataset_directory(dataset_id, root), output, progress=progress)
        weights = any((output / name).is_file() for name in ('model.safetensors', 'pytorch_model.bin', 'model.safetensors.index.json', 'pytorch_model.bin.index.json'))
        if not math.isfinite(loss) or not weights or not (output / 'config.json').is_file() or not (output / 'preprocessor_config.json').is_file():
            raise ValueError('Invalid Whisper checkpoint.')
        report = json.loads((output / 'evaluation.json').read_text())
        accepted, reason = activation_decision(report, dataset)
        if accepted:
            atomic_json(root / 'active.json', dict(id=job_id, model_path=str(output.resolve()), base_model=record['base_model']))
        record.update(status='completed', progress=100, loss=loss, evaluation=report,
                      activated=accepted, activation_reason=reason)
    except DatasetValidationError as exc:
        record.update(status='failed', error=str(exc))
    except ImportError:
        record.update(status='failed', error='Whisper training dependencies are unavailable. Install the backend ASR extra.')
    except MemoryError:
        record.update(status='failed', error='Not enough memory for Whisper training.')
    except OSError:
        record.update(status='failed', error='Whisper model or checkpoint unavailable. Check model access and disk space.')
    except Exception:
        record.update(status='failed', error='Whisper training failed. Check model, processor and short-audio configuration.')
    finally:
        atomic_json(path, record)
        if lock_fd is not None:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)


def main():
    root, job_id, dataset_id, fd = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
    try:
        run_job(root, job_id, dataset_id, lock_fd=fd)
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
