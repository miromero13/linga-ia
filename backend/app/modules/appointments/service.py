"""Transactional and audited appointment operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...shared.audit import record_audit
from ..patients.models import Patient
from ..staff.models import Staff
from .models import Appointment


class AppointmentNotFoundError(Exception):
    """An appointment or referenced record does not exist."""


class AppointmentConflictError(Exception):
    """The physician already has an appointment at the requested time."""


class AppointmentStateError(Exception):
    """The appointment cannot transition from its current state."""


def _verify_references(db: Session, patient_id: int, physician_id: int) -> None:
    if db.get(Patient, patient_id) is None or db.get(Staff, physician_id) is None:
        raise AppointmentNotFoundError


def _has_conflict(db: Session, physician_id: int, starts_at, *, excluding: int | None = None) -> bool:
    query = select(Appointment.id).where(
        Appointment.physician_id == physician_id,
        Appointment.starts_at == starts_at,
        Appointment.status != "cancelled",
    )
    if excluding is not None:
        query = query.where(Appointment.id != excluding)
    return db.scalar(query) is not None


def _commit(db: Session, appointment: Appointment, *, action: str, actor_id: int) -> Appointment:
    try:
        db.add(appointment)
        db.flush()
        record_audit(db, action=action, resource=f"appointment:{appointment.id}", result="success", actor_id=actor_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppointmentConflictError from exc
    db.refresh(appointment)
    return appointment


def schedule_appointment(db: Session, values: dict, actor_id: int) -> Appointment:
    _verify_references(db, values["patient_id"], values["physician_id"])
    if _has_conflict(db, values["physician_id"], values["starts_at"]):
        raise AppointmentConflictError
    appointment = Appointment(**values, status="scheduled")
    return _commit(db, appointment, action="appointment_scheduled", actor_id=actor_id)


def list_appointments(db: Session, patient_id: int | None = None) -> list[Appointment]:
    query = select(Appointment).order_by(Appointment.starts_at, Appointment.id)
    if patient_id is not None:
        query = query.where(Appointment.patient_id == patient_id)
    return list(db.scalars(query))


def reschedule_appointment(db: Session, appointment_id: int, starts_at, actor_id: int) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentNotFoundError
    if appointment.status != "scheduled":
        raise AppointmentStateError
    if _has_conflict(db, appointment.physician_id, starts_at, excluding=appointment.id):
        raise AppointmentConflictError
    appointment.starts_at = starts_at
    return _commit(db, appointment, action="appointment_rescheduled", actor_id=actor_id)


def cancel_appointment(db: Session, appointment_id: int, actor_id: int) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentNotFoundError
    if appointment.status != "scheduled":
        raise AppointmentStateError
    appointment.status = "cancelled"
    return _commit(db, appointment, action="appointment_cancelled", actor_id=actor_id)
