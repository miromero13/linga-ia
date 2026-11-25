"""Report and audit API contracts."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class LanguageReport(BaseModel):
    language: str
    consultations: int


class StaffReport(BaseModel):
    staff_id: int
    staff_name: str
    consultations: int


class ReportSummary(BaseModel):
    from_date: date | None
    to_date: date | None
    language: str | None
    staff_id: int | None
    total_appointments: int
    scheduled_appointments: int
    cancelled_appointments: int
    total_consultations: int
    by_language: list[LanguageReport]
    by_staff: list[StaffReport]


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    action: str
    resource: str
    result: str
    occurred_at: datetime


class AuditEventList(BaseModel):
    items: list[AuditEventResponse]
    page: int
    page_size: int
    total: int
