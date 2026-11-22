"""Stable public HTTP routes for the local application foundation."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    """Return a stable response for local and deployment health checks."""

    return {"status": "ok", "service": "lingaia-backend"}
