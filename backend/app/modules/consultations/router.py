"""Protected HTTP endpoints for clinical consultations."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.dependencies import require_permission
from ...db.session import get_db
from ..auth.models import User
from ..appointments.models import Appointment
from ..appointments.service import physician_can_access_patient
from ..patients.models import Patient
from ..staff.models import Staff
from .models import Consultation
from .schemas import ConsultationCreate, ConsultationResponse, ConsultationUpdate
from .service import DuplicateAppointmentConsultationError, create_consultation, list_patient_consultations, update_consultation

router = APIRouter(tags=["consultations"])
consultations_router = APIRouter(prefix="/consultations")


@consultations_router.post("", response_model=ConsultationResponse, status_code=status.HTTP_201_CREATED)
def post_consultation(payload: ConsultationCreate, db: Session = Depends(get_db), actor: User = Depends(require_permission("consultations:write"))) -> Consultation:
    patient = db.get(Patient, payload.patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    staff = db.get(Staff, payload.staff_id)
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff member not found.")
    if payload.appointment_id is not None:
        appointment = db.get(Appointment, payload.appointment_id)
        if appointment is None:
            raise HTTPException(status_code=404, detail="Appointment not found.")
        if appointment.patient_id != patient.id or appointment.physician_id != staff.id:
            raise HTTPException(status_code=409, detail="Appointment does not match the patient and staff member.")
        if "Physician" in {role.name for role in actor.roles} and not physician_can_access_patient(db, actor, patient.id):
            raise HTTPException(status_code=403, detail="The consultation is no longer active.")
    try:
        return create_consultation(
            db,
            patient=patient,
            staff=staff,
            values=payload.model_dump(exclude={"patient_id", "staff_id"}),
            actor_id=actor.id,
        )
    except DuplicateAppointmentConsultationError as exc:
        raise HTTPException(status_code=409, detail="This appointment already has a consultation.") from exc


@consultations_router.get("/{consultation_id}", response_model=ConsultationResponse)
def get_consultation(consultation_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("consultations:read"))) -> Consultation:
    consultation = db.get(Consultation, consultation_id)
    if consultation is None:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    if not physician_can_access_patient(db, actor, consultation.patient_id):
        raise HTTPException(status_code=403, detail="Patient details are only available during an assigned consultation.")
    return consultation


@consultations_router.patch("/{consultation_id}", response_model=ConsultationResponse)
def patch_consultation(consultation_id: int, payload: ConsultationUpdate, db: Session = Depends(get_db), actor: User = Depends(require_permission("consultations:write"))) -> Consultation:
    consultation = db.get(Consultation, consultation_id)
    if consultation is None:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    if not physician_can_access_patient(db, actor, consultation.patient_id):
        raise HTTPException(status_code=403, detail="Patient details are only available during an assigned consultation.")
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=422, detail="At least one consultation field must be provided.")
    return update_consultation(db, consultation, values, actor.id)


@consultations_router.get("/patients/{patient_id}/consultations", response_model=list[ConsultationResponse])
def get_patient_history(patient_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("consultations:read"))) -> list[Consultation]:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if not physician_can_access_patient(db, actor, patient_id):
        raise HTTPException(status_code=403, detail="Patient details are only available during an assigned consultation.")
    return list_patient_consultations(db, patient_id)


router.include_router(consultations_router)
