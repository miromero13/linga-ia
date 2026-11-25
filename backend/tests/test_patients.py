from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.appointments.models import Appointment
from app.modules.auth.models import Permission, Role, User
from app.modules.patients.models import Patient, VitalSign
from app.modules.staff.models import Staff


@pytest.fixture
def patient_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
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
    role = Role(name="Administrator", description="Administrator")
    user = User(email="staff@example.com", display_name="Staff", password_hash="unused", roles=[role])
    db.add(user)
    db.commit()
    db.refresh(user)
    user_id = user.id
    db.close()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def token(user_id: int) -> dict[str, str]:
    value, _ = create_access_token(user_id, [])
    return {"Authorization": f"Bearer {value}"}


def grant(factory, keys: list[str]) -> None:
    db = factory()
    role = db.scalar(select(Role))
    assigned = []
    for key in keys:
        permission = db.scalar(select(Permission).where(Permission.key == key))
        if permission is None:
            permission = Permission(key=key, description=key)
            db.add(permission)
            db.flush()
        assigned.append(permission)
    role.permissions = assigned
    db.commit()
    db.close()


def payload(identity="123"):
    return {"identity_type": "national_id", "identity_number": identity, "first_name": "Ana", "last_name": "Quispe", "birth_date": "1990-02-03", "sex": "female", "origin": "Puno", "maternal_language": "Quechua"}


def test_patient_routes_require_permission(patient_client):
    client, factory = patient_client
    db = factory()
    user_id = db.scalar(select(User.id))
    db.close()
    assert client.get("/patients").status_code == 401
    assert client.get("/patients", headers=token(user_id)).status_code == 403
    assert client.post("/patients", json=payload(), headers=token(user_id)).status_code == 403
    assert client.post("/patients/1/vitals", json={}, headers=token(user_id)).status_code == 403


def test_duplicate_identity_rejected_without_mutating_stored_patient(patient_client):
    client, factory = patient_client
    db = factory()
    uid = db.scalar(select(User.id))
    db.close()
    grant(factory, ["patients:write", "patients:read"])
    headers = token(uid)
    assert client.post("/patients", json=payload(), headers=headers).status_code == 201
    before = client.get("/patients", headers=headers).json()
    duplicate = payload()
    duplicate["first_name"] = "Changed"
    response = client.post("/patients", json=duplicate, headers=headers)
    assert response.status_code == 409
    assert client.get("/patients", headers=headers).json() == before
    db = factory()
    assert len(list(db.scalars(select(Patient)))) == 1
    assert db.scalar(select(Patient.first_name)) == "Ana"
    db.close()


def test_administrator_can_read_but_not_write_vitals(patient_client):
    client, factory = patient_client
    db = factory()
    uid = db.scalar(select(User.id))
    db.close()
    grant(factory, ["patients:write", "patients:read", "vitals:read"])
    headers = token(uid)
    created = client.post("/patients", json=payload(), headers=headers)
    assert created.status_code == 201
    patient_id = created.json()["id"]
    assert client.get(f"/patients/{patient_id}/vitals", headers=headers).status_code == 200
    vital = {"recorded_at": "2025-01-01T10:00:00Z", "temperature_c": 36.7, "heart_rate_bpm": 72, "respiratory_rate": 16, "systolic_bp": 118, "diastolic_bp": 76, "oxygen_saturation": 98}
    assert client.post(f"/patients/{patient_id}/vitals", json=vital, headers=headers).status_code == 403


def test_patient_role_permissions_and_vital_persistence(patient_client):
    client, factory = patient_client
    db = factory()
    uid = db.scalar(select(User.id))
    db.close()
    grant(factory, ["patients:write", "patients:read", "patients:details"])
    read_headers = token(uid)
    created = client.post("/patients", json=payload(), headers=read_headers)
    assert created.status_code == 201
    pid = created.json()["id"]
    assert client.get(f"/patients/{pid}", headers=read_headers).status_code == 200
    grant(factory, ["patients:read"])
    assert client.get(f"/patients/{pid}", headers=read_headers).status_code == 403
    assert client.patch(f"/patients/{pid}", json={"first_name": "Eve"}, headers=read_headers).status_code == 403
    assert client.get(f"/patients/{pid}/vitals", headers=read_headers).status_code == 403
    vital = {"recorded_at": "2025-01-01T10:00:00Z", "temperature_c": 36.7, "heart_rate_bpm": 72, "respiratory_rate": 16, "systolic_bp": 118, "diastolic_bp": 76, "oxygen_saturation": 98}
    db = factory()
    staff = Staff(full_name="Dr. One", position="Physician", status="active")
    db.add(staff)
    db.flush()
    appointment = Appointment(patient_id=pid, physician_id=staff.id, starts_at=datetime(2030, 1, 1, 10, tzinfo=timezone.utc), reason="Control")
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    appointment_id = appointment.id
    db.close()
    grant(factory, ["vitals:write", "vitals:read"])
    headers = token(uid)
    response = client.post(f"/patients/{pid}/vitals", json={**vital, "appointment_id": appointment_id}, headers=headers)
    assert response.status_code == 201
    duplicate = client.post(f"/patients/{pid}/vitals", json={**vital, "appointment_id": appointment_id}, headers=headers)
    assert duplicate.status_code == 409
    listed = client.get(f"/patients/{pid}/vitals", headers=headers)
    assert listed.status_code == 200 and len(listed.json()) == 1 and listed.json()[0]["appointment_id"] == appointment_id
    db = factory()
    assert len(list(db.scalars(select(VitalSign)))) == 1
    db.close()
