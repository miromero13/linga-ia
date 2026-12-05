"""Composition router for stable application modules."""

from fastapi import APIRouter

from .routes import router as health_router
from ..modules.appointments.router import router as appointments_router
from ..modules.auth.router import router as auth_router
from ..modules.certificates.router import router as certificates_router
from ..modules.consultations.router import router as consultations_router
from ..modules.patients.router import router as patients_router
from ..modules.reports.router import router as reports_router
from ..modules.staff.router import router as staff_router
from ..modules.users.router import router as users_router
from ..modules.translator.router import router as translator_router
from ..modules.datasets.router import router as datasets_router

router = APIRouter()
router.include_router(health_router)
for module_router in (
    auth_router,
    users_router,
    staff_router,
    patients_router,
    appointments_router,
    consultations_router,
    reports_router,
    certificates_router,
    translator_router,
    datasets_router,
):
    router.include_router(module_router)
