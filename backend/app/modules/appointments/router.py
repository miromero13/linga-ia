"""HTTP boundary for appointment scheduling."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.dependencies import require_permission
from ...db.session import get_db
from ..auth.models import User
from .models import Appointment
from .schemas import AppointmentCreate, AppointmentReschedule, AppointmentResponse
from .service import (
    AppointmentConflictError,
    AppointmentNotFoundError,
    AppointmentStateError,
    cancel_appointment,
    list_appointments,
    reschedule_appointment,
    schedule_appointment,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("", response_model=list[AppointmentResponse])
def get_appointments(
    patient_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("appointments:read")),
) -> list[Appointment]:
    return list_appointments(db, patient_id, actor)


@router.post("", response_model=AppointmentResponse, status_code=201)
def post_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("appointments:write")),
) -> Appointment:
    try:
        return schedule_appointment(db, payload.model_dump(), actor.id)
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=409, detail="The physician already has an appointment at this time.") from exc
    except AppointmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Patient or physician not found.") from exc


@router.patch("/{appointment_id}", response_model=AppointmentResponse)
def patch_appointment(
    appointment_id: int,
    payload: AppointmentReschedule,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("appointments:write")),
) -> Appointment:
    try:
        return reschedule_appointment(db, appointment_id, payload.starts_at, payload.reason, actor.id)
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=409, detail="The physician already has an appointment at this time.") from exc
    except AppointmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Appointment not found.") from exc
    except AppointmentStateError as exc:
        raise HTTPException(status_code=409, detail="Only scheduled appointments can be rescheduled.") from exc


@router.post("/{appointment_id}/cancel", response_model=AppointmentResponse)
def post_cancel_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("appointments:write")),
) -> Appointment:
    try:
        return cancel_appointment(db, appointment_id, actor.id)
    except AppointmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Appointment not found.") from exc
    except AppointmentStateError as exc:
        raise HTTPException(status_code=409, detail="Only scheduled appointments can be cancelled.") from exc
