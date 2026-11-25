"""Patient and vital-sign business operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ...shared.audit import record_audit
from ..appointments.models import Appointment
from .models import Patient, VitalSign
from .repository import find_identity


class DuplicatePatientError(Exception):
    pass


class VitalAppointmentError(Exception):
    pass


def create_patient(db: Session, values: dict, actor_id: int) -> Patient:
    if find_identity(db, values["identity_type"], values["identity_number"]):
        raise DuplicatePatientError
    patient = Patient(**values)
    db.add(patient)
    db.flush()
    db.commit()
    record_audit(action="patient_created", resource=f"patient:{patient.id}", result="success", actor_id=actor_id)
    db.refresh(patient)
    return patient


def update_patient(db: Session, patient: Patient, values: dict, actor_id: int) -> Patient:
    identity_type = values.get("identity_type", patient.identity_type)
    identity_number = values.get("identity_number", patient.identity_number)
    existing = find_identity(db, identity_type, identity_number)
    if existing is not None and existing.id != patient.id:
        raise DuplicatePatientError
    for key, value in values.items():
        setattr(patient, key, value)
    db.flush()
    db.commit()
    record_audit(action="patient_updated", resource=f"patient:{patient.id}", result="success", actor_id=actor_id)
    db.refresh(patient)
    return patient


def create_vital(db: Session, patient: Patient, values: dict, actor_id: int) -> VitalSign:
    appointment_id = values.get("appointment_id")
    if appointment_id is not None:
        appointment = db.get(Appointment, appointment_id)
        if appointment is None or appointment.patient_id != patient.id:
            raise VitalAppointmentError
        if appointment.status != "scheduled":
            raise VitalAppointmentError
        if db.scalar(select(VitalSign.id).where(VitalSign.appointment_id == appointment_id)) is not None:
            raise VitalAppointmentError
    vital = VitalSign(patient_id=patient.id, **values)
    try:
        if appointment is not None:
            appointment.status = "ready_for_consultation"
        db.add(vital)
        db.flush()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise VitalAppointmentError from exc
    record_audit(action="vital_sign_recorded", resource=f"patient:{patient.id}/vital:{vital.id}", result="success", actor_id=actor_id)
    db.refresh(vital)
    return vital
