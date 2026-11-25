"""Staff HTTP contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StaffCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["Physician", "Nurse"]
    full_name: str = Field(min_length=1, max_length=160)
    position: str = Field(min_length=1, max_length=120)
    specialty: str | None = Field(default=None, max_length=120)


class StaffUpdateRequest(BaseModel):
    user_id: int | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    position: str | None = Field(default=None, min_length=1, max_length=120)
    specialty: str | None = Field(default=None, max_length=120)


class StaffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None
    full_name: str
    position: str
    specialty: str | None
    status: str


class StaffListResponse(BaseModel):
    items: list[StaffResponse]
    total: int
