"""Encrypted local-file audit event persistence."""

from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import tempfile

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel

from ..core.config import settings


class AuditEvent(BaseModel):
    """Describe a security or clinical action without storing secrets."""

    id: int
    action: str
    resource: str
    actor_id: int | None = None
    result: str
    occurred_at: datetime


def _cipher() -> Fernet:
    try:
        return Fernet(settings.audit_encryption_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise ValueError("AUDIT_ENCRYPTION_KEY must be a valid Fernet key.") from exc


def record_audit(
    *, action: str, resource: str, result: str,
    actor_id: int | None = None, metadata: dict[str, object] | None = None,
) -> AuditEvent:
    """Append an audit event using a process lock and atomic encrypted replacement."""
    path = Path(settings.audit_storage_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    os.chmod(lock_path, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        events = _read_events(path)
        event = AuditEvent(
            id=max((item["id"] for item in events), default=0) + 1,
            action=action, resource=resource, actor_id=actor_id, result=result,
            occurred_at=datetime.now(timezone.utc),
        )
        events.append(event.model_dump(mode="json") | ({"metadata": metadata} if metadata else {}))
        encrypted = _cipher().encrypt(json.dumps(events, separators=(",", ":")).encode())
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(encrypted)
                output.flush()
                os.fsync(output.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
            os.chmod(path, 0o600)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return event


def read_audit_events() -> list[AuditEvent]:
    """Decrypt all audit records under a shared lock; reject unauthenticated data."""
    path = Path(settings.audit_storage_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    os.chmod(lock_path, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_SH)
        if path.exists():
            os.chmod(path, 0o600)
        events = _read_events(path)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return [AuditEvent.model_validate(item) for item in events]


def _read_events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        payload = _cipher().decrypt(path.read_bytes())
        value = json.loads(payload)
    except (InvalidToken, OSError, json.JSONDecodeError) as exc:
        raise ValueError("Audit storage cannot be authenticated or read.") from exc
    if not isinstance(value, list):
        raise ValueError("Audit storage has an invalid format.")
    return value
