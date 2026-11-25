"""Protected operational reports and audit endpoints."""

from datetime import date
import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.dependencies import require_permission
from ...core.config import settings
from ...db.session import get_db
from ..auth.models import User
from .schemas import AuditEventList, ReportSummary
from .service import build_summary, list_audit_events

router = APIRouter(tags=["reports"])
reports_router = APIRouter(prefix="/reports")
audit_router = APIRouter(prefix="/audit")


@reports_router.get("/summary", response_model=ReportSummary)
def get_report_summary(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    language: str | None = Query(default=None, max_length=100),
    staff_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _actor: User = Depends(require_permission("reports:read")),
) -> ReportSummary:
    if from_date is not None and to_date is not None and from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be before or equal to to_date.")
    return build_summary(
        db,
        from_date=from_date,
        to_date=to_date,
        language=language,
        staff_id=staff_id,
    )


@audit_router.get("", response_model=AuditEventList)
def get_audit_events(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    view_key: str | None = Header(default=None, alias="X-Audit-View-Key"),
    _actor: User = Depends(require_permission("audit:read")),
) -> AuditEventList:
    if view_key is None or not hmac.compare_digest(view_key, settings.audit_view_key):
        raise HTTPException(status_code=403, detail="Invalid or missing audit viewing key.")
    return list_audit_events(page=page, page_size=page_size)


router.include_router(reports_router)
router.include_router(audit_router)
