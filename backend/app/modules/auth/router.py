"""Authentication transport boundary; behavior is implemented in Sprint 1."""

from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])
