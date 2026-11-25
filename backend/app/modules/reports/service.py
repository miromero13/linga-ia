"""Read-only operational report and audit queries."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..appointments.models import Appointment
from ..consultations.models import Consultation
from ..patients.models import Patient
from ..staff.models import Staff
from ...shared.models import AuditEventRecord
from .schemas import AuditEventList, AuditEventResponse, LanguageReport, ReportSummary, StaffReport


def _bounds(from_date: date | None, to_date: date | None) -> tuple[datetime | None, datetime | None]:
    start = datetime.combine(from_date, time.min, tzinfo=timezone.utc) if from_date else None
    end = (
        datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        if to_date
        else None
    )
    return start, end


def _appointment_query(
    from_date: date | None,
    to_date: date | None,
    language: str | None,
    staff_id: int | None,
):
    start, end = _bounds(from_date, to_date)
    query = select(Appointment).join(Patient, Patient.id == Appointment.patient_id)
    if start is not None:
        query = query.where(Appointment.starts_at >= start)
    if end is not None:
        query = query.where(Appointment.starts_at < end)
    if language is not None:
        query = query.where(Patient.maternal_language == language)
    if staff_id is not None:
        query = query.where(Appointment.physician_id == staff_id)
    return query


def _consultation_query(
    from_date: date | None,
    to_date: date | None,
    language: str | None,
    staff_id: int | None,
):
    start, end = _bounds(from_date, to_date)
    query = (
        select(Consultation)
        .join(Patient, Patient.id == Consultation.patient_id)
        .join(Staff, Staff.id == Consultation.staff_id)
    )
    if start is not None:
        query = query.where(Consultation.created_at >= start)
    if end is not None:
        query = query.where(Consultation.created_at < end)
    if language is not None:
        query = query.where(Patient.maternal_language == language)
    if staff_id is not None:
        query = query.where(Consultation.staff_id == staff_id)
    return query


def build_summary(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    language: str | None = None,
    staff_id: int | None = None,
) -> ReportSummary:
    appointments = list(db.scalars(_appointment_query(from_date, to_date, language, staff_id)))
    consultations = list(db.scalars(_consultation_query(from_date, to_date, language, staff_id)))

    language_counts = db.execute(
        select(Patient.maternal_language, func.count(Consultation.id))
        .join(Consultation, Consultation.patient_id == Patient.id)
        .where(Consultation.id.in_([item.id for item in consultations]))
        .group_by(Patient.maternal_language)
        .order_by(Patient.maternal_language)
    ).all() if consultations else []
    staff_counts = db.execute(
        select(Staff.id, Staff.full_name, func.count(Consultation.id))
        .join(Consultation, Consultation.staff_id == Staff.id)
        .where(Consultation.id.in_([item.id for item in consultations]))
        .group_by(Staff.id, Staff.full_name)
        .order_by(Staff.full_name)
    ).all() if consultations else []

    return ReportSummary(
        from_date=from_date,
        to_date=to_date,
        language=language,
        staff_id=staff_id,
        total_appointments=len(appointments),
        scheduled_appointments=sum(item.status == "scheduled" for item in appointments),
        cancelled_appointments=sum(item.status == "cancelled" for item in appointments),
        total_consultations=len(consultations),
        by_language=[LanguageReport(language=row[0], consultations=row[1]) for row in language_counts],
        by_staff=[StaffReport(staff_id=row[0], staff_name=row[1], consultations=row[2]) for row in staff_counts],
    )


def _masked_resource(resource: str) -> str:
    resource_type = resource.split(":", 1)[0].strip() or "resource"
    return f"{resource_type}:***"


def list_audit_events(db: Session, *, page: int, page_size: int) -> AuditEventList:
    total = db.scalar(select(func.count()).select_from(AuditEventRecord)) or 0
    events = db.scalars(
        select(AuditEventRecord)
        .order_by(AuditEventRecord.occurred_at.desc(), AuditEventRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AuditEventResponse(
            id=event.id,
            actor_id=event.actor_id,
            action=event.action,
            resource=_masked_resource(event.resource),
            result=event.result,
            occurred_at=event.occurred_at,
        )
        for event in events
    ]
    return AuditEventList(items=items, page=page, page_size=page_size, total=total)
