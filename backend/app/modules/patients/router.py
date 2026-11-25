"""HTTP boundary for patient and vital-sign records."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ...core.dependencies import require_permission
from ...db.session import get_db
from ..auth.models import User
from ..appointments.models import Appointment
from ..staff.models import Staff
from ..appointments.service import physician_can_access_patient
from .models import Patient
from .repository import list_patients, list_vitals
from .schemas import PatientCreate, PatientList, PatientResponse, PatientUpdate, VitalSignCreate, VitalSignResponse
from .service import DuplicatePatientError, VitalAppointmentError, create_patient, create_vital, update_patient

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=PatientList)
def get_patients(search: str | None = Query(default=None, max_length=160), db: Session = Depends(get_db), _actor: User = Depends(require_permission("patients:read"))) -> PatientList:
    items = list_patients(db, search)
    return PatientList(items=items, total=len(items))


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def post_patient(payload: PatientCreate, db: Session = Depends(get_db), actor: User = Depends(require_permission("patients:write"))) -> PatientResponse:
    try:
        return create_patient(db, payload.model_dump(), actor.id)
    except DuplicatePatientError as exc:
        raise HTTPException(status_code=409, detail="A patient with this identity already exists.") from exc


@router.get("/{patient_id}", response_model=PatientResponse)
def get_patient(patient_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("patients:details"))) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if not physician_can_access_patient(db, actor, patient_id):
        raise HTTPException(status_code=403, detail="Patient details are only available during an assigned consultation.")
    return patient


@router.patch("/{patient_id}", response_model=PatientResponse)
def patch_patient(patient_id: int, payload: PatientUpdate, db: Session = Depends(get_db), actor: User = Depends(require_permission("patients:write"))) -> PatientResponse:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    try:
        return update_patient(db, patient, payload.model_dump(exclude_unset=True), actor.id)
    except DuplicatePatientError as exc:
        raise HTTPException(status_code=409, detail="A patient with this identity already exists.") from exc


@router.get("/{patient_id}/vitals", response_model=list[VitalSignResponse])
def get_vitals(patient_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("vitals:read"))) -> list:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if not physician_can_access_patient(db, actor, patient_id):
        raise HTTPException(status_code=403, detail="Patient details are only available during an assigned consultation.")
    return list_vitals(db, patient_id)


@router.post("/{patient_id}/vitals", response_model=VitalSignResponse, status_code=status.HTTP_201_CREATED)
def post_vital(patient_id: int, payload: VitalSignCreate, db: Session = Depends(get_db), actor: User = Depends(require_permission("vitals:write"))) -> VitalSignResponse:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if "Nurse" in {role.name for role in actor.roles} and payload.appointment_id is not None:
        appointment = db.get(Appointment, payload.appointment_id)
        staff = db.scalar(select(Staff).where(Staff.user_id == actor.id))
        if appointment is None or staff is None or appointment.nurse_id != staff.id:
            raise HTTPException(status_code=403, detail="This appointment is not assigned to you.")
    try:
        return create_vital(db, patient, payload.model_dump(), actor.id)
    except VitalAppointmentError as exc:
        raise HTTPException(status_code=409, detail="This appointment already has vital signs or does not belong to the patient.") from exc
