"""User and RBAC administration business rules."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ...core.security import hash_password
from ...shared.audit import record_audit
from ..auth.models import Permission, RefreshSession, Role, User
from .repository import get_role_by_name, get_user, get_user_by_email


class DuplicateUserError(Exception):
    """Raised when an email is already registered."""


class UnknownRoleError(Exception):
    """Raised when a request references a role not present in the catalog."""


DEFAULT_PERMISSIONS: dict[str, str] = {
    "users:read": "Read users and role assignments",
    "users:write": "Create and edit users and role assignments",
    "users:deactivate": "Deactivate user accounts",
    "roles:read": "Read roles and permissions",
    "roles:write": "Manage role permissions",
    "staff:read": "Read staff profiles",
    "staff:write": "Create and edit staff profiles",
    "patients:read": "Read patient records",
    "patients:details": "Read detailed patient clinical data",
    "patients:write": "Create and edit patient records",
    "vitals:read": "Read patient vital signs",
    "vitals:write": "Record patient vital signs",
    "audit:read": "Read audit events",
    "translations:use": "Use speech recognition and translation",
    "consultations:read": "Read clinical consultations",
    "consultations:write": "Create and edit clinical consultations",
    "appointments:read": "Read appointments",
    "appointments:write": "Schedule and manage appointments",
    "reports:read": "Read operational reports",
}

DEFAULT_ROLES: dict[str, tuple[str, ...]] = {
    "Administrator": tuple(
        permission
        for permission in DEFAULT_PERMISSIONS
        if permission not in {"vitals:write", "consultations:write"}
    ),
    "Physician": (
        "patients:details",
        "vitals:read",
        "translations:use",
        "consultations:read",
        "consultations:write",
        "appointments:read",
    ),
    "Nurse": ("patients:read", "vitals:read", "vitals:write", "staff:read", "appointments:read"),
    "Administrative staff": (
        "patients:read",
        "patients:write",
        "staff:read",
        "appointments:read",
        "appointments:write",
    ),
    "Patient": ("patients:read", "vitals:read"),
}


def serialize_user(user: User) -> dict[str, object]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "status": user.status,
        "roles": sorted(role.name for role in user.roles),
        "permissions": sorted(
            {permission.key for role in user.roles for permission in role.permissions}
        ),
    }


def resolve_roles(db: Session, role_names: list[str]) -> list[Role]:
    roles = [get_role_by_name(db, name) for name in sorted(set(role_names))]
    if any(role is None for role in roles):
        raise UnknownRoleError
    return [role for role in roles if role is not None]


def create_user(db: Session, *, email: str, display_name: str, password: str, roles: list[str], actor_id: int | None = None) -> User:
    normalized_email = email.strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateUserError
    user = User(
        email=normalized_email,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
        roles=resolve_roles(db, roles),
    )
    db.add(user)
    db.flush()
    db.commit()
    record_audit(
        action="user_created",
        resource=f"user:{user.id}",
        result="success",
        actor_id=actor_id,
    )
    db.refresh(user)
    return user


def update_user(
    db: Session,
    user: User,
    *,
    email: str | None,
    display_name: str | None,
    password: str | None,
    roles: list[str] | None,
    actor_id: int,
) -> User:
    if email is not None:
        normalized_email = email.strip().lower()
        existing = get_user_by_email(db, normalized_email)
        if existing is not None and existing.id != user.id:
            raise DuplicateUserError
        user.email = normalized_email
    if display_name is not None:
        user.display_name = display_name.strip()
    if password is not None:
        user.password_hash = hash_password(password)
    if roles is not None:
        user.roles = resolve_roles(db, roles)
    db.commit()
    record_audit(
        action="user_updated",
        resource=f"user:{user.id}",
        result="success",
        actor_id=actor_id,
    )
    db.refresh(user)
    return user


def deactivate_user(db: Session, user: User, actor_id: int) -> None:
    user.status = "inactive"
    db.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    db.commit()
    record_audit(
        action="user_deactivated",
        resource=f"user:{user.id}",
        result="success",
        actor_id=actor_id,
    )


def seed_initial_rbac(db: Session, *, commit: bool = True) -> None:
    """Idempotently create the stable permission and role catalog."""

    permissions = {
        permission.key: permission
        for permission in db.scalars(select(Permission)).all()
    }
    for key, description in DEFAULT_PERMISSIONS.items():
        if key not in permissions:
            permission = Permission(key=key, description=description)
            db.add(permission)
            permissions[key] = permission
    db.flush()

    roles = {role.name: role for role in db.scalars(select(Role)).all()}
    for name, permission_keys in DEFAULT_ROLES.items():
        role = roles.get(name)
        if role is None:
            role = Role(name=name, description=f"{name} role")
            db.add(role)
            roles[name] = role
        role.permissions = [permissions[key] for key in permission_keys]
    db.flush()
    if commit:
        db.commit()
