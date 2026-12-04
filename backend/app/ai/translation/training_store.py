"""Private, atomic persistence for local text training jobs."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

MAX_ROWS = 5000


def training_root() -> Path:
    backend = Path(__file__).resolve().parents[3]
    configured = os.getenv("TRANSLATION_TRAINING_ROOT")
    root = Path(configured) if configured else backend / "data/translation-training"
    if not root.is_absolute() or not root.resolve().is_relative_to(backend):
        raise ValueError("Training root must be an absolute path inside the backend directory.")
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    return root


def validate_rows(rows: object) -> list[dict[str, str]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("Provide between 1 and 5000 rows.")
    seen: set[str] = set()
    sources: dict[str, str] = {}
    normalized = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid training row.")
        values = {}
        for field in ("id", "source_language", "source_text", "target_language", "target_text"):
            value = row.get(field)
            limit = 200 if field == "id" else 2000
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(f"Invalid {field}: provide nonblank text up to {limit} characters.")
            values[field] = value.strip()
        if values["id"] in seen:
            raise ValueError("Row IDs must be unique.")
        if values["source_language"] != "quy" or values["target_language"] != "es":
            raise ValueError("Only quy-to-es rows are supported.")
        source, target = values["source_text"], values["target_text"]
        if source in sources and sources[source] != target:
            raise ValueError("Conflicting duplicate source text.")
        seen.add(values["id"])
        sources[source] = target
        normalized.append(values)
    return normalized


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def active_record(root: Path | None = None) -> dict[str, str] | None:
    root = root or training_root()
    try:
        data = json.loads((root / "active.json").read_text())
        if not all(isinstance(data.get(key), str) and data[key] for key in ("id", "path", "base_model")):
            return None
        model = (root / data["path"]).resolve()
        if not model.is_relative_to((root / "models").resolve()) or not model.is_dir():
            return None
        return {**data, "model_path": str(model)}
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def active_checkpoint(root: Path | None = None) -> tuple[str, str] | None:
    record = active_record(root)
    return (record["id"], record["model_path"]) if record else None
