"""Translation and language-capability HTTP routes."""

from fastapi import APIRouter, Depends

from ...ai.asr.capabilities import language_capabilities
from ...core.dependencies import require_permission
from ..auth.models import User

router = APIRouter(prefix="/translations", tags=["translations"])


@router.get("/languages")
def list_language_capabilities(
    _user: User = Depends(require_permission("translations:use")),
) -> dict[str, object]:
    """Return configured ASR language readiness for the authenticated user."""

    return {"languages": language_capabilities()}
