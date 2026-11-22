"""Patient and vital-sign data access."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from .models import Patient, VitalSign


def find_identity(db: Session, identity_type: str, identity_number: str) -> Patient | None:
    return db.scalar(select(Patient).where(Patient.identity_type == identity_type, Patient.identity_number == identity_number))


def list_patients(db: Session, search: str | None = None) -> list[Patient]:
    statement = select(Patient).order_by(Patient.last_name, Patient.first_name)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Patient.first_name.ilike(term), Patient.last_name.ilike(term), Patient.identity_number.ilike(term)))
    return list(db.scalars(statement).all())


def list_vitals(db: Session, patient_id: int) -> list[VitalSign]:
    return list(db.scalars(select(VitalSign).where(VitalSign.patient_id == patient_id).order_by(VitalSign.recorded_at.desc())).all())
