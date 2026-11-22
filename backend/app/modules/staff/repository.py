"""Staff persistence queries."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .models import Staff


def get_staff(db: Session, staff_id: int) -> Staff | None:
    return db.get(Staff, staff_id)


def list_staff(db: Session, search: str | None = None, status_filter: str | None = None) -> tuple[list[Staff], int]:
    statement = select(Staff).order_by(Staff.full_name, Staff.id)
    count = select(func.count()).select_from(Staff)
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
