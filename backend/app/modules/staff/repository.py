"""Staff persistence queries."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth.models import Role, User, user_roles
from .models import Staff

CLINICAL_ROLE_NAMES = ("Physician", "Nurse")


def get_staff(db: Session, staff_id: int) -> Staff | None:
    return db.get(Staff, staff_id)


def list_staff(db: Session, search: str | None = None, status_filter: str | None = None) -> tuple[list[Staff], int]:
    clinical_ids = (
        select(Staff.id)
        .join(User, User.id == Staff.user_id)
        .join(user_roles, user_roles.c.user_id == User.id)
        .join(Role, Role.id == user_roles.c.role_id)
        .where(Role.name.in_(CLINICAL_ROLE_NAMES))
        .distinct()
    )
    statement = select(Staff).where(Staff.id.in_(clinical_ids)).order_by(Staff.full_name, Staff.id)
    count = select(func.count()).select_from(Staff).where(Staff.id.in_(clinical_ids))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        condition = or_(Staff.full_name.ilike(pattern), Staff.position.ilike(pattern), Staff.specialty.ilike(pattern))
        statement, count = statement.where(condition), count.where(condition)
    if status_filter:
        statement, count = statement.where(Staff.status == status_filter), count.where(Staff.status == status_filter)
    return list(db.scalars(statement).all()), db.scalar(count) or 0


def user_link_exists(db: Session, user_id: int, excluding: int | None = None) -> bool:
    query = select(Staff.id).where(Staff.user_id == user_id)
    if excluding is not None:
        query = query.where(Staff.id != excluding)
    return db.scalar(query) is not None
