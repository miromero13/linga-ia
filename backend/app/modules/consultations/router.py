"""Consultation transport boundary; behavior is implemented in Sprint 3."""

from fastapi import APIRouter

router = APIRouter(prefix="/consultations", tags=["consultations"])
