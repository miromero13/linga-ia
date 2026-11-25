"""Transactional and audited appointment operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...shared.audit import record_audit
from ..auth.models import User
from ..auth.service import user_permissions
from ..patients.models import Patient
from ..staff.models import Staff
from .models import Appointment


class AppointmentNotFoundError(Exception):
    """An appointment or referenced record does not exist."""


class AppointmentConflictError(Exception):
    """The physician already has an appointment at the requested time."""


class AppointmentStateError(Exception):
    """The appointment cannot transition from its current state."""


def _verify_references(db: Session, patient_id: int, physician_id: int, nurse_id: int | None) -> None:
    if db.get(Patient, patient_id) is None or db.get(Staff, physician_id) is None or (nurse_id is not None and db.get(Staff, nurse_id) is None):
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
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppointmentConflictError from exc
    record_audit(action=action, resource=f"appointment:{appointment.id}", result="success", actor_id=actor_id)
    db.refresh(appointment)
    return appointment


def schedule_appointment(db: Session, values: dict, actor_id: int) -> Appointment:
    _verify_references(db, values["patient_id"], values["physician_id"], values.get("nurse_id"))
    if _has_conflict(db, values["physician_id"], values["starts_at"]):
        raise AppointmentConflictError
    appointment = Appointment(**values, status="scheduled")
    return _commit(db, appointment, action="appointment_scheduled", actor_id=actor_id)


def physician_can_access_patient(db: Session, actor: User, patient_id: int) -> bool:
    """Allow a physician to see a patient only during an unfinished assigned appointment."""
    permissions = user_permissions(actor)
    if "Physician" not in {role.name for role in actor.roles}:
        return "Nurse" not in {role.name for role in actor.roles}
    staff = db.scalar(select(Staff).where(Staff.user_id == actor.id))
    if staff is None:
        return False
    return db.scalar(
        select(Appointment.id).where(
            Appointment.patient_id == patient_id,
            Appointment.physician_id == staff.id,
            Appointment.status == "ready_for_consultation",
            ~Appointment.consultation.has(),
        )
    ) is not None


def list_appointments(db: Session, patient_id: int | None = None, actor: User | None = None) -> list[Appointment]:
    query = select(Appointment).order_by(Appointment.starts_at, Appointment.id)
    if patient_id is not None:
        query = query.where(Appointment.patient_id == patient_id)
    if actor is not None and "appointments:write" not in user_permissions(actor):
        staff = db.scalar(select(Staff).where(Staff.user_id == actor.id))
        if staff is None:
            return []
        role_names = {role.name for role in actor.roles}
        query = query.where(Appointment.nurse_id == staff.id if "Nurse" in role_names else Appointment.physician_id == staff.id)
    return list(db.scalars(query))


def reschedule_appointment(db: Session, appointment_id: int, starts_at, reason: str, actor_id: int) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentNotFoundError
    if appointment.status != "scheduled":
        raise AppointmentStateError
    if _has_conflict(db, appointment.physician_id, starts_at, excluding=appointment.id):
        raise AppointmentConflictError
    appointment.starts_at = starts_at
    appointment.reschedule_reason = reason.strip()
    return _commit(db, appointment, action="appointment_rescheduled", actor_id=actor_id)


def cancel_appointment(db: Session, appointment_id: int, actor_id: int) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentNotFoundError
    if appointment.status != "scheduled":
        raise AppointmentStateError
    appointment.status = "cancelled"
    return _commit(db, appointment, action="appointment_cancelled", actor_id=actor_id)
