"""Audit event contract used by sensitive application services."""

from datetime import datetime

from pydantic import BaseModel


class AuditEvent(BaseModel):
    """Describe a security or clinical action without storing secrets."""

    action: str
    resource: str
    actor_id: int | None = None
    result: str
    occurred_at: datetime
