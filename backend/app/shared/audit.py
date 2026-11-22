"""Audit event contract used by sensitive application services."""

from datetime import datetime

from pydantic import BaseModel
from sqlalchemy.orm import Session

from .models import AuditEventRecord


class AuditEvent(BaseModel):
    """Describe a security or clinical action without storing secrets."""

    action: str
    resource: str
    actor_id: int | None = None
    result: str
    occurred_at: datetime


def record_audit(
    db: Session,
    *,
    action: str,
    resource: str,
    result: str,
    actor_id: int | None = None,
    metadata: dict[str, object] | None = None,
) -> AuditEventRecord:
    """Stage an audit event in the current transaction."""

    event = AuditEventRecord(
        actor_id=actor_id,
        action=action,
        resource=resource,
        result=result,
        metadata_json=metadata,
    )
    db.add(event)
    return event
