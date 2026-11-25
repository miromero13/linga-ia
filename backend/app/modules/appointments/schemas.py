"""Appointment API contracts and validation."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Appointment time must include a timezone.")
    return value.astimezone(timezone.utc)


class AppointmentCreate(BaseModel):
    patient_id: int = Field(gt=0)
    physician_id: int = Field(gt=0)
    starts_at: datetime
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("starts_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        return _utc_datetime(value)

    @field_validator("reason")
    @classmethod
    def nonblank_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reason must not be blank.")
        return value


class AppointmentReschedule(BaseModel):
    starts_at: datetime

    @field_validator("starts_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        return _utc_datetime(value)


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    physician_id: int
    starts_at: datetime
    reason: str
    status: str
