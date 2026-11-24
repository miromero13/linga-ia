"""HTTP application entry point for the LingaIA translator."""

import uuid

from fastapi import Body, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .api.router import router as api_router
from .core.config import settings
from .core.dependencies import require_permission
from .modules.translations import transport as translation_transport


frontend_origin = settings.frontend_origin
allowed_origins = [settings.frontend_origin]
if frontend_origin and frontend_origin not in allowed_origins:
    allowed_origins.append(frontend_origin)

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="Foundation transport for the LingaIA real-time voice translator.",
)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.post(
    "/transcribe",
    dependencies=[Depends(require_permission("translations:use"))],
)
async def transcribe(
    pcm_data: bytes = Body(..., media_type="application/octet-stream"),
    language_code: str = Query(...),
) -> dict[str, str | None]:
    """Transcribe one complete 16 kHz mono PCM recording."""

    request_id = uuid.uuid4().hex
    language_code = language_code.strip()
    if language_code not in translation_transport.SUPPORTED_LANGUAGE_CODES:
        raise HTTPException(status_code=400, detail="Unsupported ASR language.")
    if not pcm_data or len(pcm_data) % translation_transport.PCM_BYTES_PER_SAMPLE:
        raise HTTPException(
            status_code=400,
            detail="PCM audio must contain complete 16-bit samples.",
        )

    try:
        await translation_transport.live_asr.ensure_language(language_code)
        source_text = await translation_transport.live_asr.transcribe(
            pcm_data,
            language_code,
            sample_rate_hz=translation_transport.PCM_SAMPLE_RATE_HZ,
            channels=translation_transport.PCM_CHANNELS,
        )
    except Exception as exception:
        translation_transport.logger.warning(
            "Complete audio transcription failed request_id=%s language=%s detail=%s",
            request_id,
            language_code,
            translation_transport.bounded_log_detail(exception),
        )
        raise HTTPException(
            status_code=503,
            detail=translation_transport.describe_asr_exception(exception),
        ) from exception

    try:
        translation = await translation_transport.translator.translate(
            source_text, language_code
        )
    except Exception as exception:
        translation_transport.logger.warning(
            "Complete audio translation failed request_id=%s language=%s detail=%s",
            request_id,
            language_code,
            translation_transport.bounded_log_detail(exception),
        )
        raise HTTPException(
            status_code=503,
            detail=translation_transport.describe_translation_exception(exception),
        ) from exception

    return {"source_text": source_text, "translation": translation}
