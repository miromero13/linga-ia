"""Transactional consultation persistence and audit operations."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...shared.audit import record_audit
from ..patients.models import Patient
from ..staff.models import Staff
from .models import Consultation


def list_patient_consultations(db: Session, patient_id: int) -> list[Consultation]:
    return list(db.scalars(select(Consultation).where(Consultation.patient_id == patient_id).order_by(Consultation.created_at.desc(), Consultation.id.desc())))


def create_consultation(db: Session, *, patient: Patient, staff: Staff, values: dict, actor_id: int) -> Consultation:
    consultation = Consultation(patient_id=patient.id, staff_id=staff.id, **values)
    try:
        db.add(consultation)
        db.flush()
        record_audit(db, action="consultation_created", resource=f"consultation:{consultation.id}", result="success", actor_id=actor_id)
        db.commit()
        db.refresh(consultation)
        return consultation
    except Exception:
        db.rollback()
        raise


def update_consultation(db: Session, consultation: Consultation, values: dict, actor_id: int) -> Consultation:
    try:
        for key, value in values.items():
            setattr(consultation, key, value)
        db.flush()
        record_audit(db, action="consultation_updated", resource=f"consultation:{consultation.id}", result="success", actor_id=actor_id)
        db.commit()
        db.refresh(consultation)
        return consultation
    except Exception:
        db.rollback()
        raise
