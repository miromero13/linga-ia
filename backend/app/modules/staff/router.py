"""Staff transport boundary."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.dependencies import require_permission
from ...db.session import get_db
from ..auth.models import User
from .models import Staff
from .repository import get_staff, list_staff
from .schemas import StaffCreateRequest, StaffListResponse, StaffResponse, StaffUpdateRequest
from .service import DuplicateStaffAccountError, DuplicateStaffUserError, UnknownStaffRoleError, create_staff, set_staff_status, update_staff

router = APIRouter(prefix="/staff", tags=["staff"])


@router.get("", response_model=StaffListResponse)
def get_staff_list(search: str | None = Query(default=None, max_length=160), status_filter: str | None = Query(default=None, alias="status"), db: Session = Depends(get_db), _actor: User = Depends(require_permission("staff:read"))) -> StaffListResponse:
    items, total = list_staff(db, search, status_filter)
    return StaffListResponse(items=items, total=total)


@router.post("", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
def create_staff_endpoint(payload: StaffCreateRequest, db: Session = Depends(get_db), actor: User = Depends(require_permission("staff:write"))) -> Staff:
    try:
        return create_staff(db, email=payload.email, password=payload.password, role=payload.role, full_name=payload.full_name, position=payload.position, specialty=payload.specialty, actor_id=actor.id)
    except DuplicateStaffAccountError as exc:
        raise HTTPException(409, "A user account with this email already exists or is already linked to a staff profile.") from exc
    except UnknownStaffRoleError as exc:
        raise HTTPException(400, "The selected staff role is invalid.") from exc


@router.patch("/{staff_id}", response_model=StaffResponse)
def update_staff_endpoint(staff_id: int, payload: StaffUpdateRequest, db: Session = Depends(get_db), actor: User = Depends(require_permission("staff:write"))) -> Staff:
    staff = get_staff(db, staff_id)
    if staff is None:
        raise HTTPException(404, "Staff profile not found.")
    fields = payload.model_dump(exclude_unset=True)
    try:
        return update_staff(db, staff, user_id=payload.user_id, fields=fields, actor_id=actor.id)
    except DuplicateStaffUserError as exc:
        raise HTTPException(409, "A user account is already linked to a staff profile.") from exc


@router.post("/{staff_id}/deactivate", response_model=StaffResponse)
def deactivate_staff_endpoint(staff_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("staff:write"))) -> Staff:
    staff = get_staff(db, staff_id)
    if staff is None:
        raise HTTPException(404, "Staff profile not found.")
    return set_staff_status(db, staff, "inactive", actor.id)
