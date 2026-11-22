"""Patient transport boundary; behavior is implemented in Sprint 1."""

from fastapi import APIRouter

router = APIRouter(prefix="/patients", tags=["patients"])
