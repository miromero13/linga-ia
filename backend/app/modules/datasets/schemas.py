"""Public response contract for dataset listing and imports."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DatasetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    language: Literal["qu", "gn", "ay"]
    phrase_count: int
    word_count: int
    status: Literal["simulated"]
    created_at: datetime


class DatasetList(BaseModel):
    items: list[DatasetSummary]
