"""Staff management rules and audited writes."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...core.security import hash_password
from ...shared.audit import record_audit
from ..auth.models import Role, User
from ..users.repository import get_user_by_email
from .models import Staff
from .repository import list_staff, user_link_exists


class DuplicateStaffUserError(Exception):
    """A user account is already linked to another staff profile."""


class DuplicateStaffAccountError(Exception):
    """A clinical staff account email is already registered."""


class UnknownStaffRoleError(Exception):
    """The requested clinical role is not in the clinical role catalog."""


CLINICAL_ROLE_NAMES = {"Physician", "Nurse"}


def create_staff(db: Session, *, email: str, password: str, role: str, full_name: str, position: str, specialty: str | None, actor_id: int) -> Staff:
    normalized_email = email.strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateStaffAccountError
    if role not in CLINICAL_ROLE_NAMES:
        raise UnknownStaffRoleError
    account_role = db.scalar(select(Role).where(Role.name == role))
    if account_role is None:
        raise UnknownStaffRoleError

    user = User(
        email=normalized_email,
        display_name=full_name.strip(),
        password_hash=hash_password(password),
        roles=[account_role],
    )
    db.add(user)
    db.flush()
    staff = Staff(user_id=user.id, full_name=full_name.strip(), position=position.strip(), specialty=specialty.strip() if specialty else None)
    db.add(staff)
    try:
        db.flush()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateStaffAccountError from exc
    record_audit(action="user_created", resource=f"user:{user.id}", result="success", actor_id=actor_id)
    record_audit(action="staff_created", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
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
    db.commit()
    record_audit(action="staff_updated", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
    db.refresh(staff)
    return staff


def set_staff_status(db: Session, staff: Staff, status: str, actor_id: int) -> Staff:
    staff.status = status
    db.commit()
    record_audit(action=f"staff_{status}", resource=f"staff:{staff.id}", result="success", actor_id=actor_id)
    db.refresh(staff)
    return staff
