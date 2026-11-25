"""User administration request and response contracts."""

from typing import Literal

from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    id: int
    email: str
    display_name: str
    status: str
    roles: list[str]
    permissions: list[str]


class UserCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["Administrator", "Administrative staff"]


class UserUpdateRequest(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=320)
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    password: str | None = Field(default=None, min_length=8, max_length=256)
    roles: list[str] | None = None


class RoleResponse(BaseModel):
    id: int
    name: str
    description: str
    permissions: list[str]


class PermissionResponse(BaseModel):
    id: int
    key: str
    description: str


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
