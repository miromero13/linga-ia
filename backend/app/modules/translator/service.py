"""Bounded provider-call lifecycle and metadata-only watchdog operations."""

from datetime import datetime, timedelta, timezone
import asyncio

import requests
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.config import settings
from ...db.session import SessionLocal
from ..auth.models import User
from ..appointments.models import Appointment
from ..patients.models import Patient
from ..staff.models import Staff
from ..auth.service import user_permissions
from .models import TranslatorCall, TranslatorContext

def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def authorized(db: Session, actor: User, context: TranslatorContext) -> bool:
    actor_row = db.scalar(select(User).where(User.id == actor.id).execution_options(populate_existing=True))
    if actor_row is None or actor_row.status != "active":
        return False
    db.expire(actor_row, ["roles"])
    actor = actor_row
    roles = {role.name for role in actor.roles}
    if context.workflow == "standalone":
        from .router import language
        selected = language(context.patient_language)
        return (
            bool({"Administrative staff", "Administrator"} & roles)
            and context.patient_id is None
            and context.appointment_id is None
            and selected is not None
            and selected[0] != "es"
            and selected[0] == context.patient_language
        )
    patient = db.get(Patient, context.patient_id)
    appointment = db.get(Appointment, context.appointment_id)
    if patient is not None:
        db.refresh(patient)
    if appointment is not None:
        db.refresh(appointment)
        db.expire(appointment, ["consultation"])
    staff = db.scalar(select(Staff).where(Staff.user_id == actor.id))
    if staff is not None:
        db.refresh(staff)
    if not patient or not appointment or appointment.patient_id != patient.id or not staff:
        return False
    for role in actor.roles:
        db.expire(role, ["permissions"])
    permissions = set(user_permissions(actor))
    if context.workflow == "vitals":
        valid = "Nurse" in roles and "vitals:write" in permissions and appointment.nurse_id == staff.id and appointment.status == "scheduled"
    elif context.workflow == "consultation":
        valid = "Physician" in roles and "consultations:write" in permissions and appointment.physician_id == staff.id and appointment.status == "ready_for_consultation" and appointment.consultation is None
    else:
        return False
    from .router import language
    translated = language(patient.maternal_language)
    return valid and translated is not None and translated[0] != "es" and translated[0] == context.patient_language


def remote_close(call_id: str) -> bool:
    """Perform a bounded provider hangup; treat already-closed or WebRTC-only responses as closed."""
    if not settings.openai_api_key:
        return False
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    try:
        response = requests.post(
            f"https://api.openai.com/v1/realtime/calls/{call_id}/hangup",
            headers=headers,
            timeout=(3, 5),
        )
        if response.status_code in (200, 202, 204, 404):
            return True
        if response.status_code in (400, 405):
            # WebRTC calls terminate via peer connection close and may reject SIP hangup endpoints.
            fallback = requests.delete(
                f"https://api.openai.com/v1/realtime/calls/{call_id}",
                headers=headers,
                timeout=(3, 5),
            )
            return fallback.status_code in (200, 202, 204, 400, 404, 405)
        return False
    except requests.RequestException:
        return False


def close_metadata(db: Session, call: TranslatorCall, *, now: datetime | None = None) -> bool:
    if call.status == "closed" and call.close_confirmed:
        return True
    current_time = now or datetime.now(timezone.utc)
    if not call.provider_call_id:
        call.status = "failed"
        call.closed_at = current_time
        call.close_confirmed = True
        db.flush()
        return True
    confirmed = remote_close(call.provider_call_id)
    if confirmed:
        call.status = "closed"
        call.closed_at = current_time
        call.close_confirmed = True
    elif current_time - aware(call.started_at) >= timedelta(seconds=settings.openai_realtime_max_session_seconds):
        call.status = "closed"
        call.closed_at = current_time
        call.close_confirmed = False
    else:
        call.status = "unconfirmed"
        call.close_confirmed = False
    db.flush()
    return confirmed


def record_provider_cleanup(db: Session, reservation_id: str, provider_call_id: str, started_at: datetime) -> bool:
    """Close a late upstream result and attach its ID to the durable reservation."""
    confirmed = remote_close(provider_call_id)
    try:
        call = db.scalar(select(TranslatorCall).where(TranslatorCall.id == reservation_id).with_for_update().execution_options(populate_existing=True))
        if call is None:
            return False
        call.provider_call_id = provider_call_id
        call.status = "closed" if confirmed else "unconfirmed"
        call.closed_at = datetime.now(timezone.utc) if confirmed else None
        call.last_activity_at = started_at
        call.close_confirmed = confirmed
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        return False
    return confirmed


def close_context_calls(db: Session, context_id: str) -> bool:
    calls = list(db.scalars(select(TranslatorCall).where(
        TranslatorCall.context_id == context_id,
        TranslatorCall.status.in_(("creating", "active", "unconfirmed")),
    ).with_for_update()))
    okay = True
    for call in calls:
        okay = close_metadata(db, call) and okay
    db.commit()
    return okay


def revoke_actor_contexts(db: Session, actor_id: int) -> None:
    """Best-effort logout cleanup; tolerate pre-0014 installations."""
    try:
        contexts = list(db.scalars(select(TranslatorContext).where(
            TranslatorContext.actor_id == actor_id, TranslatorContext.status == "active"
        ).with_for_update()))
        ids = [context.id for context in contexts]
        for context in contexts:
            context.status = "revoked"
        db.flush()
        for context_id in ids:
            calls = list(db.scalars(select(TranslatorCall).where(
                TranslatorCall.context_id == context_id,
                TranslatorCall.status.in_(("creating", "active", "unconfirmed")),
            ).with_for_update()))
            for call in calls:
                close_metadata(db, call)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Revision 0014 may not have been applied; logout must still complete.


def watchdog_once() -> None:
    now = datetime.now(timezone.utc)
    try:
        with SessionLocal() as db:
            contexts = list(db.scalars(select(TranslatorContext).where(TranslatorContext.status == "active")))
            for context in contexts:
                actor = db.get(User, context.actor_id)
                expired = aware(context.expires_at) <= now
                if not actor or actor.status != "active" or expired or not authorized(db, actor, context):
                    context.status = "expired" if expired else "revoked"
            db.flush()
            calls = list(db.scalars(select(TranslatorCall).where(TranslatorCall.status.in_(("creating", "active", "unconfirmed"))).with_for_update()))
            for call in calls:
                context = db.get(TranslatorContext, call.context_id)
                started = aware(call.started_at)
                activity = aware(call.last_activity_at)
                expired = not context or context.status != "active" or aware(context.expires_at) <= now
                idle = now - activity >= timedelta(seconds=settings.openai_realtime_idle_timeout_seconds)
                maximum = now - started >= timedelta(seconds=settings.openai_realtime_max_session_seconds)
                if expired or idle or maximum or call.status == "unconfirmed":
                    close_metadata(db, call, now=now)
            db.commit()
    except SQLAlchemyError:
        # Before the additive migration, or during transient DB outages, leave
        # calls unconfirmed and let the next bounded watchdog pass retry.
        return
    except Exception:
        # Keep the lifecycle worker alive without logging request/provider data.
        return


async def watchdog_loop() -> None:
    while True:
        await asyncio.to_thread(watchdog_once)
        await asyncio.sleep(5)


async def shutdown_calls() -> None:
    await asyncio.to_thread(_shutdown_calls)


def _shutdown_calls() -> None:
    try:
        with SessionLocal() as db:
            calls = list(db.scalars(select(TranslatorCall).where(TranslatorCall.status.in_(("creating", "active", "unconfirmed"))).with_for_update()))
            for call in calls:
                close_metadata(db, call)
            db.commit()
    except SQLAlchemyError:
        return
