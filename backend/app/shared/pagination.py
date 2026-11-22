"""Pagination contracts shared by list endpoints."""

from pydantic import BaseModel, Field


class PageRequest(BaseModel):
    """Bounded offset pagination parameters."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
