from collections.abc import Generator
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.modules.auth.models import Permission, Role, User
from app.modules.consultations.models import Consultation
from app.modules.consultations.router import router
from app.modules.patients.models import Patient
from app.modules.staff.models import Staff
from app.shared.models import AuditEventRecord


@pytest.fixture
def consultation_api() -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, str], int, int], None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    db = factory()
    read = Permission(key="consultations:read", description="Read consultations")
    write = Permission(key="consultations:write", description="Write consultations")
    admin_role = Role(name="Consultation admin", description="Consultations", permissions=[read, write])
    reader_role = Role(name="Consultation reader", description="Read consultations", permissions=[read])
    denied_role = Role(name="Denied consultation", description="No consultation access")
    users = [
        User(email=f"{name}@example.com", display_name=name, password_hash="unused", roles=[role])
        for name, role in (("admin", admin_role), ("reader", reader_role), ("denied", denied_role))
    ]
    patient = Patient(identity_type="national_id", identity_number="P-1", first_name="Ana", last_name="Quispe", birth_date=date(1990, 2, 3), sex="female", origin="Puno", maternal_language="Quechua")
    staff = Staff(full_name="Dr Example", position="Doctor")
    db.add_all([*users, patient, staff])
    db.commit()
    tokens = {}
    for user in users:
        db.refresh(user)
        tokens[user.display_name] = create_access_token(user.id, [p.key for r in user.roles for p in r.permissions])[0]
    patient_id, staff_id = patient.id, staff.id
    db.close()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory, tokens, patient_id, staff_id
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def consultation_payload(patient_id: int, staff_id: int) -> dict:
    return {"patient_id": patient_id, "staff_id": staff_id, "diagnosis": "Acute cough", "prescription": "Rest and fluids", "evolution": "Improving"}


def test_create_consultation_and_read_patient_history_are_audited(consultation_api):
    client, factory, tokens, patient_id, staff_id = consultation_api
    headers = auth(tokens["admin"])
    created = client.post("/consultations", json=consultation_payload(patient_id, staff_id), headers=headers)
    assert created.status_code == 201, created.text
    assert {key: created.json()[key] for key in ("patient_id", "staff_id", "diagnosis", "prescription", "evolution")} == {**consultation_payload(patient_id, staff_id)}
    history = client.get(f"/consultations/patients/{patient_id}/consultations", headers=auth(tokens["reader"]))
    assert history.status_code == 200 and len(history.json()) == 1
    assert history.json()[0]["diagnosis"] == "Acute cough"
    db = factory()
    record = db.scalar(select(Consultation))
    assert record is not None and record.patient_id == patient_id and record.staff_id == staff_id
    assert db.scalar(select(func.count()).select_from(AuditEventRecord)) == 1
    db.close()


def test_invalid_consultation_is_rejected_without_record_or_audit(consultation_api):
    client, factory, tokens, patient_id, staff_id = consultation_api
    invalid = consultation_payload(patient_id, staff_id)
    invalid["diagnosis"] = "   "
    response = client.post("/consultations", json=invalid, headers=auth(tokens["admin"]))
    assert response.status_code == 422
    db = factory()
    assert db.scalar(select(func.count()).select_from(Consultation)) == 0
    assert db.scalar(select(func.count()).select_from(AuditEventRecord)) == 0
    db.close()


def test_consultation_routes_enforce_read_and_write_permissions(consultation_api):
    client, factory, tokens, patient_id, staff_id = consultation_api
    payload = consultation_payload(patient_id, staff_id)
    assert client.post("/consultations", json=payload).status_code == 401
    assert client.post("/consultations", json=payload, headers=auth(tokens["reader"])).status_code == 403
    assert client.get(f"/consultations/patients/{patient_id}/consultations", headers=auth(tokens["denied"])).status_code == 403
    assert client.get(f"/consultations/patients/{patient_id}/consultations").status_code == 401
    db = factory()
    assert db.scalar(select(func.count()).select_from(Consultation)) == 0
    assert db.scalar(select(func.count()).select_from(AuditEventRecord)) == 0
    db.close()
