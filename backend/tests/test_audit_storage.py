from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from app.core.config import settings
from app.shared.audit import read_audit_events, record_audit


def test_audit_file_is_encrypted_and_round_trips():
    path = Path(settings.audit_storage_path)
    event = record_audit(action="patient_viewed", resource="patient:123", result="success", actor_id=7)

    ciphertext = path.read_bytes()
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.with_suffix(path.suffix + ".lock").stat().st_mode & 0o777 == 0o600
    assert b"patient_viewed" not in ciphertext
    assert b"patient:123" not in ciphertext
    assert Fernet(settings.audit_encryption_key.encode()).decrypt(ciphertext)
    events = read_audit_events()
    assert len(events) == 1
    assert events[0].id == event.id
    assert events[0].resource == "patient:123"


def test_audit_authentication_rejects_modified_ciphertext():
    path = Path(settings.audit_storage_path)
    record_audit(action="test", resource="resource:1", result="success")
    path.write_bytes(path.read_bytes()[:-2] + b"xx")

    with pytest.raises(ValueError, match="cannot be authenticated"):
        read_audit_events()
