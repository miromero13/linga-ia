"""Patient and vital-sign business operations."""

from sqlalchemy.orm import Session
from ...shared.audit import record_audit
from .models import Patient, VitalSign
from .repository import find_identity


class DuplicatePatientError(Exception):
    pass


def create_patient(db: Session, values: dict, actor_id: int) -> Patient:
    if find_identity(db, values["identity_type"], values["identity_number"]):
        raise DuplicatePatientError
    patient = Patient(**values)
    db.add(patient)
    db.flush()
    record_audit(db, action="patient_created", resource=f"patient:{patient.id}", result="success", actor_id=actor_id)
    db.commit()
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
    record_audit(db, action="patient_updated", resource=f"patient:{patient.id}", result="success", actor_id=actor_id)
    db.commit()
    db.refresh(patient)
    return patient


def create_vital(db: Session, patient: Patient, values: dict, actor_id: int) -> VitalSign:
    vital = VitalSign(patient_id=patient.id, **values)
    db.add(vital)
    db.flush()
    record_audit(db, action="vital_sign_recorded", resource=f"patient:{patient.id}/vital:{vital.id}", result="success", actor_id=actor_id)
    db.commit()
    db.refresh(vital)
    return vital
