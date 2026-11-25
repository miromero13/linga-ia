"""Public consultation request and response contracts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConsultationFields(BaseModel):
    diagnosis: str = Field(min_length=1, max_length=4000)
    prescription: str | None = Field(default=None, max_length=4000)
    evolution: str | None = Field(default=None, max_length=4000)

    @field_validator("diagnosis", "prescription", "evolution")
    @classmethod
    def nonblank_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Field must not be blank.")
        return value


class ConsultationCreate(ConsultationFields):
    appointment_id: int | None = Field(default=None, gt=0)
    patient_id: int = Field(gt=0)
    staff_id: int = Field(gt=0)


class ConsultationUpdate(ConsultationFields):
    diagnosis: str | None = Field(default=None, min_length=1, max_length=4000)


class ConsultationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_id: int | None
    patient_id: int
    staff_id: int
    diagnosis: str
    prescription: str | None
    evolution: str | None
    created_at: datetime
    updated_at: datetime
