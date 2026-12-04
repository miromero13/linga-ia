"""Administrator-only private WAV ingestion and ASR training control."""
from __future__ import annotations

import asyncio
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from ...ai.asr.training_dataset import DatasetValidationError, MAX_ZIP_BYTES, decode_wav, inspect_archive, validate_rows
from ...ai.asr.training_jobs import acquire_training_lock, latest_job
from ...ai.asr.training_store import active_record, atomic_json, dataset_directory, read_dataset, training_root
from ...ai.asr.trained import base_model_id
from ...core.dependencies import get_current_user
from ...modules.auth.models import User

router = APIRouter(prefix='/asr-training', tags=['asr-training'])


def admin(user: User = Depends(get_current_user)) -> User:
    if not any(role.name == 'Administrator' for role in user.roles):
        raise HTTPException(403, detail='Administrator access required.')
    return user


def storage_root():
    try:
        return training_root()
    except (OSError, ValueError) as exc:
        raise HTTPException(503, detail='ASR training storage is unavailable.') from exc


async def bounded_body(request: Request, limit: int):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, detail='Upload exceeds the permitted size.')
        body.extend(chunk)
    return bytes(body)


async def request_json(request: Request):
    try:
        value = json.loads(await bounded_body(request, 4 * 1024 * 1024))
        if not isinstance(value, dict):
            raise ValueError
        return value
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, detail='Invalid JSON request.') from exc


def get_dataset(dataset_id, root):
    try:
        return read_dataset(dataset_id, root)
    except (OSError, ValueError) as exc:
        raise HTTPException(404, detail='Dataset not found.') from exc


@router.post('/datasets', status_code=201)
async def create_dataset(request: Request, _user: User = Depends(admin)):
    payload = await request_json(request)
    try:
        rows = validate_rows(payload.get('rows'))
        root = storage_root()
        dataset_id = uuid.uuid4().hex
        directory = dataset_directory(dataset_id, root)
        directory.mkdir(parents=True, mode=0o700)
        atomic_json(directory / 'manifest.json', dict(id=dataset_id, ready=False, rows=rows))
        return dict(id=dataset_id, rows=len(rows), ready=False)
    except DatasetValidationError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, detail='ASR training storage is unavailable.') from exc


def commit_archive(root, dataset_id, content):
    directory = dataset_directory(dataset_id, root)
    metadata = get_dataset(dataset_id, root)
    if metadata.get('ready'):
        raise HTTPException(409, detail='Dataset audio is immutable after validation.')
    try:
        rows = validate_rows(metadata['rows'])
        wav_by_path, details = inspect_archive(content, rows)
        # Validate first: rejected archives cannot leave even a lock/stage file.
        fd = os.open(directory / '.upload.lock', os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise HTTPException(409, detail='Dataset audio upload is already in progress.') from exc
            # Recheck under the lock: concurrent PUTs must not overwrite audio
            # after the first request published ready=true and training started.
            if get_dataset(dataset_id, root).get('ready'):
                raise HTTPException(409, detail='Dataset audio is immutable after validation.')
            with tempfile.TemporaryDirectory(prefix='.stage-', dir=directory) as folder:
                staging = Path(folder)
                for relative, wav in wav_by_path.items():
                    target = staging.joinpath(*relative.split('/'))
                    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    target.write_bytes(wav)
                    target.chmod(0o600)
                for relative in wav_by_path:
                    target = directory.joinpath(*relative.split('/'))
                    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    os.replace(staging.joinpath(*relative.split('/')), target)
                atomic_json(directory / 'manifest.json', {**metadata, 'ready': True, **details})
        finally:
            os.close(fd)
        return dict(id=dataset_id, rows=len(rows), ready=True, summary=details['summary'])
    except DatasetValidationError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, detail='ASR training storage is unavailable.') from exc


@router.put('/datasets/{dataset_id}/audio')
async def upload_audio(dataset_id: str, request: Request, _user: User = Depends(admin)):
    if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/zip':
        raise HTTPException(415, detail='Content-Type must be application/zip.')
    root = storage_root()
    get_dataset(dataset_id, root)
    content = await bounded_body(request, MAX_ZIP_BYTES)
    return await asyncio.to_thread(commit_archive, root, dataset_id, content)


@router.post('/jobs', status_code=202)
async def start_job(request: Request, _user: User = Depends(admin)):
    payload = await request_json(request)
    dataset_id = payload.get('dataset_id')
    if not isinstance(dataset_id, str):
        raise HTTPException(422, detail='dataset_id is required.')
    root = storage_root()
    dataset = get_dataset(dataset_id, root)
    if not dataset.get('ready'):
        raise HTTPException(409, detail='Dataset is not ready for training.')
    try:
        fd = acquire_training_lock(root)
    except BlockingIOError as exc:
        raise HTTPException(409, detail='A training job is already running.') from exc
    except OSError as exc:
        raise HTTPException(503, detail='ASR training storage is unavailable.') from exc
    job_id = uuid.uuid4().hex
    record = dict(id=job_id, dataset_id=dataset_id, status='queued', progress=0, epoch=0, loss=None,
                  base_model=base_model_id(), rows=len(dataset['recordings']), error=None,
                  evaluation=None, activated=None, activation_reason=None)
    status_path = root / 'jobs' / f'{job_id}.json'
    try:
        atomic_json(status_path, record)
        subprocess.Popen(
            [sys.executable, '-m', 'app.ai.asr.training_worker', str(root), job_id, dataset_id, str(fd)],
            cwd=Path(__file__).resolve().parents[3], pass_fds=(fd,), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        return record
    except (OSError, ValueError) as exc:
        status_path.unlink(missing_ok=True)
        raise HTTPException(503, detail='Training worker could not be started.') from exc
    finally:
        os.close(fd)


@router.get('')
def status(_user: User = Depends(admin)):
    root = storage_root()
    try:
        fd = os.open(root / 'training.lock', os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                idle = True
            except BlockingIOError:
                idle = False
            job = latest_job(root)
            if idle and job and job.get('status') in {'queued', 'training'}:
                job.update(status='failed', error='Training worker stopped unexpectedly. Start a new training run.')
                atomic_json(root / 'jobs' / f"{job['id']}.json", job)
            active = active_record(root)
            return dict(job=job, active_model=dict(id=active['id'], base_model=active['base_model']) if active else None)
        finally:
            os.close(fd)
    except OSError as exc:
        raise HTTPException(503, detail='ASR training storage is unavailable.') from exc


@router.post('/test')
async def test_audio(request: Request, _user: User = Depends(admin)):
    if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'audio/wav':
        raise HTTPException(415, detail='Content-Type must be audio/wav.')
    try:
        pcm = decode_wav(await bounded_body(request, 1024 * 1024))
    except DatasetValidationError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    try:
        from ...ai.asr.trained import transcribe_for_admin
        return await asyncio.to_thread(transcribe_for_admin, pcm)
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(503, detail='ASR transcription is unavailable.') from exc
