"""Isolated worker; the inherited flock serializes all API processes."""
import fcntl
import json
import math
import sys
from pathlib import Path

from ...core.config import settings
from .training import train
from .training_quality import TrainingQualityError
from .training_dataset import prepare_dataset
from .training_evaluation import activation_decision
from .training_store import atomic_json


def run_job(root: Path, job_id: str, rows, trainer=train, lock_fd=None):
    status_path = root / "jobs" / f"{job_id}.json"
    record = dict(id=job_id, status="training", progress=0, rows=len(rows),
                  base_model=settings.translation_model_id, error=None, loss=None, epoch=0,
                  quality=None, evaluation=None, activated=None, activation_reason=None)
    try:
        if lock_fd is not None:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
        prepared = prepare_dataset(rows)
        atomic_json(status_path, record)
        output = root / "models" / job_id
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

        def update(progress, epoch, loss):
            record.update(progress=min(99, progress), epoch=epoch, loss=loss)
            report = output / 'training-evaluation.json'
            if report.is_file():
                record['evaluation'] = json.loads(report.read_text())
            atomic_json(status_path, record)

        loss = trainer(rows, output, progress=update)
        weights = any((output / name).is_file() for name in
                      ("model.safetensors", "pytorch_model.bin", "model.safetensors.index.json", "pytorch_model.bin.index.json"))
        if not math.isfinite(loss) or not weights or not (output / "config.json").is_file() or not (output / "tokenizer_config.json").is_file():
            raise RuntimeError("Invalid saved checkpoint.")
        report = json.loads((output / 'training-evaluation.json').read_text())
        expected_ids = {name: [row['id'] for row in values] for name, values in prepared['splits'].items()}
        if report.get('split_ids') != expected_ids or report.get('dataset') != prepared['summary'] or report.get('phase') != 'completed':
            raise ValueError('Saved evaluation does not match the prepared partitions.')
        accepted, reason = activation_decision(report)
        if accepted:
            atomic_json(root / "active.json", dict(id=job_id, path=f"models/{job_id}", base_model=record["base_model"]))
        record.update(status="completed", progress=100, loss=loss, error=None,
                      evaluation=report, activated=accepted, activation_reason=reason)
    except TrainingQualityError as exception:
        record.update(status='failed', error=str(exception), quality=exception.quality)
    except ImportError:
        record.update(status="failed", error="Training dependencies are unavailable. Install the backend ASR extra and required tokenizer dependencies.")
    except MemoryError:
        record.update(status="failed", error="Not enough memory for training. Configure a device with more memory.")
    except OSError:
        record.update(status="failed", error="Model or checkpoint unavailable. Check model download access and local disk space.")
    except Exception:
        record.update(status="failed", error="Training failed. Check server configuration.")
    finally:
        atomic_json(status_path, record)
        if lock_fd is not None:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)


def main():
    root, job_id, fd = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    try:
        rows = json.loads((root / "jobs" / f"{job_id}.input").read_text())
        run_job(root, job_id, rows, lock_fd=fd)
    finally:
        # OS close also releases admission on unhandled errors or termination.
        import os
        os.close(fd)


if __name__ == "__main__":
    main()
