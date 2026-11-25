from collections.abc import Generator
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.modules.appointments.models import Appointment
from app.modules.appointments.router import router
from app.modules.auth.models import Permission, Role, User
from app.modules.patients.models import Patient
from app.modules.staff.models import Staff
from app.shared.audit import read_audit_events


@pytest.fixture
def appointments_api() -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, str], int, int], None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    db = factory()
    read = Permission(key="appointments:read", description="Read appointments")
    write = Permission(key="appointments:write", description="Write appointments")
    admin = Role(name="Appointment admin", description="Appointments", permissions=[read, write])
    reader = Role(name="Appointment reader", description="Read appointments", permissions=[read])
    denied = Role(name="Appointment denied", description="No appointments")
    users = [User(email=f"{name}@example.com", display_name=name, password_hash="unused", roles=[role]) for name, role in (("admin", admin), ("reader", reader), ("denied", denied))]
    patient = Patient(identity_type="national_id", identity_number="patient-1", first_name="Ana", last_name="Quispe", birth_date=datetime(1990, 1, 1).date(), sex="female", origin="Puno", maternal_language="Quechua")
    physician = Staff(full_name="Dr. Example", position="Physician", status="active")
    db.add_all([*users, patient, physician])
    db.commit()
    for item in [*users, patient, physician]:
        db.refresh(item)
    ids = (patient.id, physician.id)
    tokens = {user.display_name: create_access_token(user.id, [permission.key for role in user.roles for permission in role.permissions])[0] for user in users}
    db.close()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory, tokens, *ids
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def appointment_payload(patient_id: int, physician_id: int, starts_at: str = "2030-01-02T10:00:00Z") -> dict[str, object]:
    return {"patient_id": patient_id, "physician_id": physician_id, "starts_at": starts_at, "reason": "Control"}


def test_appointment_routes_require_authentication_and_permissions(appointments_api):
    client, _, tokens, patient_id, physician_id = appointments_api
    payload = appointment_payload(patient_id, physician_id)
    assert client.get("/appointments").status_code == 401
    assert client.get("/appointments", headers=auth(tokens["denied"])).status_code == 403
    assert client.post("/appointments", json=payload, headers=auth(tokens["reader"])).status_code == 403
    assert client.get("/appointments", headers=auth(tokens["reader"])).status_code == 200


def test_schedule_list_reschedule_cancel_and_audit(appointments_api):
    client, factory, tokens, patient_id, physician_id = appointments_api
    headers = auth(tokens["admin"])
    created = client.post("/appointments", json=appointment_payload(patient_id, physician_id), headers=headers)
    assert created.status_code == 201, created.text
    appointment_id = created.json()["id"]
    assert created.json()["status"] == "scheduled"
    listing = client.get(f"/appointments?patient_id={patient_id}", headers=headers)
    assert listing.status_code == 200 and len(listing.json()) == 1
    rescheduled = client.patch(f"/appointments/{appointment_id}", json={"starts_at": "2030-01-02T11:00:00Z", "reason": "Cambio solicitado por el paciente"}, headers=headers)
    assert rescheduled.status_code == 200 and rescheduled.json()["starts_at"].startswith("2030-01-02T11:00:00")
    cancelled = client.post(f"/appointments/{appointment_id}/cancel", headers=headers)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    db = factory()
    assert len(read_audit_events()) == 3
    assert db.scalar(select(func.count()).select_from(Appointment)) == 1
    db.close()


def test_physician_time_conflict_rejected_without_mutation(appointments_api):
    client, factory, tokens, patient_id, physician_id = appointments_api
    headers = auth(tokens["admin"])
    payload = appointment_payload(patient_id, physician_id)
    first = client.post("/appointments", json=payload, headers=headers)
    assert first.status_code == 201
    before = client.get("/appointments", headers=headers).json()
    conflict = client.post("/appointments", json=appointment_payload(patient_id, physician_id), headers=headers)
    assert conflict.status_code == 409
    assert client.get("/appointments", headers=headers).json() == before
    db = factory()
    assert db.scalar(select(func.count()).select_from(Appointment)) == 1
    assert len(read_audit_events()) == 1
    db.close()


def test_reschedule_conflict_and_validation_preserve_stored_state(appointments_api):
    client, factory, tokens, patient_id, physician_id = appointments_api
    headers = auth(tokens["admin"])
    first = client.post("/appointments", json=appointment_payload(patient_id, physician_id), headers=headers)
    second = client.post("/appointments", json=appointment_payload(patient_id, physician_id, "2030-01-02T11:00:00Z"), headers=headers)
    assert first.status_code == second.status_code == 201
    before = client.get("/appointments", headers=headers).json()
    failed = client.patch(f"/appointments/{second.json()['id']}", json={"starts_at": "2030-01-02T10:00:00Z", "reason": "Conflicto de agenda"}, headers=headers)
    invalid = client.post("/appointments", json={**appointment_payload(patient_id, physician_id), "reason": "   "}, headers=headers)
    assert failed.status_code == 409
    assert invalid.status_code == 422
    assert client.get("/appointments", headers=headers).json() == before
    db = factory()
    assert len(read_audit_events()) == 2
    db.close()


def test_clinical_staff_only_see_assigned_appointments(appointments_api):
    client, factory, tokens, patient_id, _physician_id = appointments_api
    db = factory()
    permission = db.scalar(select(Permission).where(Permission.key == "appointments:read"))
    role = Role(name="Nurse", description="Nurse", permissions=[permission])
    nurse = User(email="nurse@example.com", display_name="Nurse", password_hash="unused", roles=[role])
    db.add(nurse)
    db.flush()
    assigned_staff = Staff(user_id=nurse.id, full_name="Nurse Example", position="Nurse", status="active")
    db.add(assigned_staff)
    db.commit()
    db.refresh(nurse)
    db.refresh(assigned_staff)
    nurse_token, _ = create_access_token(nurse.id, ["appointments:read"])
    db.close()
    assigned = client.post("/appointments", json={**appointment_payload(patient_id, assigned_staff.id, "2030-01-02T12:00:00Z"), "nurse_id": assigned_staff.id}, headers=auth(tokens["admin"]))
    assert assigned.status_code == 201
    visible = client.get("/appointments", headers=auth(nurse_token))
    assert visible.status_code == 200 and [item["id"] for item in visible.json()] == [assigned.json()["id"]]


def test_unknown_patient_and_physician_are_rejected(appointments_api):
    client, factory, tokens, patient_id, physician_id = appointments_api
    headers = auth(tokens["admin"])
    missing_patient = client.post("/appointments", json=appointment_payload(patient_id + 100, physician_id), headers=headers)
    missing_physician = client.post("/appointments", json=appointment_payload(patient_id, physician_id + 100), headers=headers)
    assert missing_patient.status_code == 404
    assert missing_physician.status_code == 404
    db = factory()
    assert db.scalar(select(func.count()).select_from(Appointment)) == 0
    assert len(read_audit_events()) == 0
    db.close()
