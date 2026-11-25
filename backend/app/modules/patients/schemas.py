"""Patient and vital-sign API contracts."""

from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PatientFields(BaseModel):
    identity_type: str = Field(min_length=1, max_length=40)
    identity_number: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date
    sex: str = Field(min_length=1, max_length=30)
    phone: str | None = Field(default=None, max_length=40)
    origin: str = Field(min_length=1, max_length=160)
    maternal_language: str = Field(min_length=1, max_length=100)
    background: str | None = Field(default=None, max_length=2000)

    @field_validator("identity_type", "identity_number", "first_name", "last_name", "sex", "origin", "maternal_language")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Field must not be blank.")
        return value


class PatientCreate(PatientFields):
    pass


class PatientUpdate(BaseModel):
    identity_type: str | None = Field(default=None, min_length=1, max_length=40)
    identity_number: str | None = Field(default=None, min_length=1, max_length=100)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    sex: str | None = Field(default=None, min_length=1, max_length=30)
    phone: str | None = Field(default=None, max_length=40)
    origin: str | None = Field(default=None, min_length=1, max_length=160)
    maternal_language: str | None = Field(default=None, min_length=1, max_length=100)
    background: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class PatientResponse(PatientFields):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str


class PatientList(BaseModel):
    items: list[PatientResponse]
    total: int


class VitalSignCreate(BaseModel):
    appointment_id: int | None = Field(default=None, gt=0)
    recorded_at: datetime
    temperature_c: float = Field(ge=25, le=45)
    heart_rate_bpm: int = Field(ge=20, le=250)
    respiratory_rate: int = Field(ge=5, le=80)
    systolic_bp: int = Field(ge=40, le=300)
    diastolic_bp: int = Field(ge=20, le=200)
    oxygen_saturation: float = Field(ge=0, le=100)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def pressure_order(self):
        if self.diastolic_bp >= self.systolic_bp:
            raise ValueError("Diastolic pressure must be lower than systolic pressure.")
        return self


class VitalSignResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    appointment_id: int | None
    recorded_at: datetime
    temperature_c: float
    heart_rate_bpm: int
    respiratory_rate: int
    systolic_bp: int
    diastolic_bp: int
    oxygen_saturation: float
    notes: str | None
