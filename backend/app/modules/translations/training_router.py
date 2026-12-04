"""Admin-only local text training API (POSIX worker admission)."""
import fcntl
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from ...ai.translation.training_store import active_record, atomic_json, training_root
from ...ai.translation.training_dataset import prepare_dataset
from ...core.config import settings
from ...core.dependencies import get_current_user
from ...modules.auth.models import User
from .training_schemas import TrainingJob, TrainingRequest, TrainingStatus

router = APIRouter(prefix="/translations/training", tags=["translation-training"])


def admin(user: User = Depends(get_current_user)) -> User:
    if not any(role.name == "Administrator" for role in user.roles):
        raise HTTPException(403, detail="Administrator access required.")
    return user


def read_job(root: Path) -> dict | None:
    files = sorted((root / "jobs").glob("*.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
    for path in files:
        try:
            return TrainingJob.model_validate_json(path.read_text()).model_dump()
        except (OSError, ValueError):
            continue
    return None


@router.post("", response_model=TrainingJob, status_code=202)
def start_training(payload: TrainingRequest, _user: User = Depends(admin)):
    try:
        rows = [row.model_dump(exclude={"audio_path"}) for row in payload.rows]
        prepare_dataset(rows)  # Reject contradictions/insufficient families before any writes.
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    fd = None
    try:
        root = training_root()
        fd = os.open(root / "training.lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise HTTPException(409, detail="A training job is already running.") from exc
        job_id = uuid.uuid4().hex
        record = dict(id=job_id, status="queued", progress=0, rows=len(rows),
                      base_model=settings.translation_model_id, error=None, loss=None, epoch=0)
        status_path = root / "jobs" / f"{job_id}.json"
        input_path = root / "jobs" / f"{job_id}.input"
        atomic_json(status_path, record)
        atomic_json(input_path, rows)
        try:
            # The child inherits this same open file description and lock. Closing
            # only the parent descriptor does not release the child's admission.
            subprocess.Popen(
                [sys.executable, "-m", "app.ai.translation.train_worker", str(root), job_id, str(fd)],
                cwd=Path(__file__).resolve().parents[3], pass_fds=(fd,),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except (OSError, ValueError) as exc:
            status_path.unlink(missing_ok=True)
            input_path.unlink(missing_ok=True)
            raise HTTPException(503, detail="Training worker could not be started.") from exc
        return record
    except HTTPException:
        raise
    except (OSError, ValueError) as exc:
        raise HTTPException(503, detail="Training storage is unavailable. Check server configuration.") from exc
    finally:
        if fd is not None:
            os.close(fd)


@router.get("", response_model=TrainingStatus)
def training_status(_user: User = Depends(admin)):
    try:
        root = training_root()
        fd = os.open(root / "training.lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                idle = True
            except BlockingIOError:
                idle = False
            # Read after admission check, not before: never overwrite a completed
            # status read just before a worker finished and released its lock.
            job = read_job(root)
            if idle and job and job["status"] in {"queued", "training"}:
                job.update(status="failed", error="Training worker stopped unexpectedly. Start a new training run.")
                atomic_json(root / "jobs" / f"{job['id']}.json", job)
            active = active_record(root)
            model = {"id": active["id"], "base_model": active["base_model"]} if active else None
            return {"job": job, "active_model": model}
        finally:
            os.close(fd)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, detail="Training storage is unavailable. Check server configuration.") from exc
