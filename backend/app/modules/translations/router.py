"""Translation transport boundary; behavior is implemented in Sprints 2 and 3."""

from fastapi import APIRouter

router = APIRouter(prefix="/translations", tags=["translations"])
