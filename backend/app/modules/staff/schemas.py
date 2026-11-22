"""Staff HTTP contracts."""

from pydantic import BaseModel, ConfigDict, Field


class StaffCreateRequest(BaseModel):
    user_id: int | None = None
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
