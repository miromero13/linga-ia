"""User, role and permission administration transport boundary."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.dependencies import require_permission
from ...db.session import get_db
from ..auth.models import Permission, Role, User
from ..auth.models import User as AuthUserModel
from .schemas import (
    PermissionResponse,
    RoleResponse,
    UserCreateRequest,
    UserListResponse,
    UserResponse,
    UserUpdateRequest,
)
from .service import (
    DuplicateUserError,
    UnknownRoleError,
    create_user,
    deactivate_user,
    serialize_user,
    update_user,
)

router = APIRouter(prefix="/users", tags=["users"])


def user_response(user: User) -> UserResponse:
    return UserResponse(**serialize_user(user))


@router.get("", response_model=UserListResponse)
def list_users(
    search: str | None = Query(default=None, max_length=160),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _actor: AuthUserModel = Depends(require_permission("users:read")),
) -> UserListResponse:
    statement = select(User).where(User.roles.any(Role.name.in_(("Administrator", "Administrative staff")))).order_by(User.display_name)
    count_statement = select(func.count()).select_from(User).where(User.roles.any(Role.name.in_(("Administrator", "Administrative staff"))))
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(User.display_name.ilike(pattern) | User.email.ilike(pattern))
        count_statement = count_statement.where(User.display_name.ilike(pattern) | User.email.ilike(pattern))
    if status_filter:
        statement = statement.where(User.status == status_filter)
        count_statement = count_statement.where(User.status == status_filter)
    users = list(db.scalars(statement).all())
    return UserListResponse(items=[user_response(user) for user in users], total=db.scalar(count_statement) or 0)


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    db: Session = Depends(get_db),
    _actor: AuthUserModel = Depends(require_permission("users:read")),
) -> list[RoleResponse]:
    roles = db.scalars(select(Role).order_by(Role.name)).all()
    return [
        RoleResponse(
            id=role.id,
            name=role.name,
            description=role.description,
            permissions=sorted(permission.key for permission in role.permissions),
        )
        for role in roles
    ]


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    db: Session = Depends(get_db),
    _actor: AuthUserModel = Depends(require_permission("users:read")),
) -> list[PermissionResponse]:
    permissions = db.scalars(select(Permission).order_by(Permission.key)).all()
    return [
        PermissionResponse(id=permission.id, key=permission.key, description=permission.description)
        for permission in permissions
    ]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user_endpoint(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    actor: AuthUserModel = Depends(require_permission("users:write")),
) -> UserResponse:
    try:
        user = create_user(
            db,
            email=payload.email,
            display_name=payload.display_name,
            password=payload.password,
            roles=[payload.role],
            actor_id=actor.id,
        )
    except DuplicateUserError as exc:
        raise HTTPException(status_code=409, detail="A user with this email already exists.") from exc
    except UnknownRoleError as exc:
        raise HTTPException(status_code=400, detail="One or more roles are invalid.") from exc
    return user_response(user)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user_endpoint(
    user_id: int,
    payload: UserUpdateRequest,
    db: Session = Depends(get_db),
    actor: AuthUserModel = Depends(require_permission("users:write")),
) -> UserResponse:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    try:
        updated = update_user(
            db,
            user,
            email=payload.email,
            display_name=payload.display_name,
            password=payload.password,
            roles=payload.roles,
            actor_id=actor.id,
        )
    except DuplicateUserError as exc:
        raise HTTPException(status_code=409, detail="A user with this email already exists.") from exc
    except UnknownRoleError as exc:
        raise HTTPException(status_code=400, detail="One or more roles are invalid.") from exc
    return user_response(updated)


@router.post("/{user_id}/deactivate", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_user_endpoint(
    user_id: int,
    db: Session = Depends(get_db),
    actor: AuthUserModel = Depends(require_permission("users:deactivate")),
) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    deactivate_user(db, user, actor.id)
