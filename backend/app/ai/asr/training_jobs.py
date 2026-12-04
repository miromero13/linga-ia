"""POSIX flock admission and job status helpers for ASR training."""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path


def acquire_training_lock(root: Path) -> int:
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(root / "training.lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise
    return fd


def latest_job(root: Path) -> dict | None:
    directory = root / "jobs"
    try:
        candidates = sorted(directory.glob("*.json"), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    except OSError:
        return None
    for path in candidates:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                return value
        except (OSError, ValueError):
            continue
    return None
