"""Shared API response contracts."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Stable error shape for future API modules."""

    detail: str


class HealthResponse(BaseModel):
    """Stable local health response."""

    status: str
    service: str
