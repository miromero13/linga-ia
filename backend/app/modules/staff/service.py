"""Staff management rules and audited writes."""

from sqlalchemy.orm import Session

from ...shared.audit import record_audit
from .models import Staff
from .repository import list_staff, user_link_exists


class DuplicateStaffUserError(Exception):
    """A user account is already linked to another staff profile."""


def create_staff(db: Session, *, user_id: int | None, full_name: str, position: str, specialty: str | None, actor_id: int) -> Staff:
    if user_id is not None and user_link_exists(db, user_id):
        raise DuplicateStaffUserError
    staff = Staff(user_id=user_id, full_name=full_name.strip(), position=position.strip(), specialty=specialty.strip() if specialty else None)
    db.add(staff)
    db.flush()
    record_audit(db, action="staff_created", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
    db.commit()
    db.refresh(staff)
    return staff


def update_staff(db: Session, staff: Staff, *, user_id: int | None, fields: dict[str, object], actor_id: int) -> Staff:
    if user_id is not None and user_link_exists(db, user_id, excluding=staff.id):
        raise DuplicateStaffUserError
    if "user_id" in fields:
        staff.user_id = user_id
    for key in ("full_name", "position", "specialty"):
        if key in fields:
            value = fields[key]
            setattr(staff, key, value.strip() if isinstance(value, str) and key != "specialty" else (value.strip() if isinstance(value, str) else value))
    record_audit(db, action="staff_updated", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
    db.commit()
    db.refresh(staff)
    return staff


def set_staff_status(db: Session, staff: Staff, status: str, actor_id: int) -> Staff:
    staff.status = status
    record_audit(db, action=f"staff_{status}", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
    db.commit()
    db.refresh(staff)
    return staff
