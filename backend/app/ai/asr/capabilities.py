"""Declared ASR language capabilities and model readiness metadata."""

from typing import TypedDict


class LanguageCapability(TypedDict):
    code: str
    label: str
    status: str
    model_family: str | None


_LANGUAGE_CAPABILITIES: tuple[LanguageCapability, ...] = (
    {
        "code": "quy",
        "label": "Quechua",
        "status": "supported",
        "model_family": "Whisper/MMS",
    },
    {
        "code": "ayr",
        "label": "Aymara",
        "status": "supported",
        "model_family": "Whisper/MMS",
    },
    {
        "code": "grn",
        "label": "Guaraní",
        "status": "unsupported",
        "model_family": None,
    },
)

SUPPORTED_LANGUAGE_CODES = frozenset(
    capability["code"]
    for capability in _LANGUAGE_CAPABILITIES
    if capability["status"] == "supported"
)


def language_capabilities() -> list[LanguageCapability]:
    """Return a stable copy of the configured language capability catalog."""

    return [dict(capability) for capability in _LANGUAGE_CAPABILITIES]
