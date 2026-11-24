"""Translation and language-capability HTTP routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from ...ai.asr.capabilities import language_capabilities
from ...core.dependencies import require_permission
from ...ai.translation.service import SOURCE_LANGUAGE_CODES
from ...modules.auth.models import User
from .schemas import TranslationRequest, TranslationResponse
from . import transport

router = APIRouter(prefix="/translations", tags=["translations"])


@router.get("/languages")
def list_language_capabilities(
    _user: User = Depends(require_permission("translations:use")),
) -> dict[str, object]:
    """Return configured ASR language readiness for the authenticated user."""

    return {"languages": language_capabilities()}


@router.post("", response_model=TranslationResponse)
async def translate_text(
    payload: TranslationRequest,
    _user: User = Depends(require_permission("translations:use")),
) -> TranslationResponse:
    """Translate source text to Spanish without persisting a clinical record."""

    if payload.source_language not in SOURCE_LANGUAGE_CODES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported translation language.",
        )

    request_id = uuid.uuid4().hex
    try:
        translated_text = await transport.translator.translate(
            payload.source_text,
            payload.source_language,
        )
    except Exception as exception:
        transport.logger.warning(
            "Translation request failed request_id=%s language=%s detail=%s",
            request_id,
            payload.source_language,
            transport.bounded_log_detail(exception),
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Translation service is unavailable.",
        ) from exception

    return TranslationResponse(
        source_language=payload.source_language,
        source_text=payload.source_text,
        translated_text=translated_text,
        target_language="es",
        model_metadata=payload.model_metadata,
    )
