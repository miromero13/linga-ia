"""Private storage primitives for administrator ASR training."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path


def training_root() -> Path:
    backend = Path(__file__).resolve().parents[3]
    configured = os.getenv("ASR_TRAINING_ROOT")
    root = Path(configured) if configured else backend / "data/asr-training"
    if not root.is_absolute() or not root.resolve().is_relative_to(backend):
        raise ValueError("ASR training root must be an absolute path inside the backend directory.")
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    return root


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    fd, temporary = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        path.chmod(0o600)
    finally:
        Path(temporary).unlink(missing_ok=True)


def dataset_directory(dataset_id: str, root: Path | None = None) -> Path:
    if not isinstance(dataset_id, str) or not re.fullmatch(r'[0-9a-f]{32}', dataset_id):
        raise ValueError('Invalid dataset id.')
    return (root or training_root()) / "datasets" / dataset_id


def read_dataset(dataset_id: str, root: Path | None = None) -> dict:
    data = json.loads((dataset_directory(dataset_id, root) / "manifest.json").read_text(encoding="utf-8"))
    if data.get("id") != dataset_id:
        raise ValueError("Dataset metadata is invalid.")
    return data


def active_record(root: Path | None = None) -> dict | None:
    root = root or training_root()
    try:
        record = json.loads((root / "active.json").read_text(encoding="utf-8"))
        if not isinstance(record, dict) or not all(isinstance(record.get(key), str) and record[key] for key in ("id", "base_model", "model_path")):
            return None
        model_path = Path(record["model_path"])
        if not model_path.is_absolute():
            return None
        model_path = model_path.resolve()
        if not model_path.is_relative_to((root / "models").resolve()) or not model_path.is_dir():
            return None
        return {"id": record["id"], "base_model": record["base_model"], "model_path": str(model_path)}
    except (OSError, ValueError, TypeError):
        return None


def active_checkpoint(root: Path | None = None) -> tuple[str, str] | None:
    record = active_record(root)
    return (record["id"], record["model_path"]) if record else None
