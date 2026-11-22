"""Certificate transport boundary; behavior is implemented in Sprint 4."""

from fastapi import APIRouter

router = APIRouter(prefix="/certificates", tags=["certificates"])
