"""Translation request and response contracts."""

from typing import Any

from pydantic import BaseModel, Field, field_validator


class TranslationRequest(BaseModel):
    source_language: str = Field(min_length=2, max_length=10)
    source_text: str = Field(min_length=1, max_length=20_000)
    model_metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_language", "source_text")
    @classmethod
    def strip_nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Field must not be blank.")
        return value


class TranslationResponse(BaseModel):
    source_language: str
    source_text: str
    translated_text: str
    target_language: str
    model_metadata: dict[str, Any]
