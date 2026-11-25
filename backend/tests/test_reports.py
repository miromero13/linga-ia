from collections.abc import Generator
from datetime import date, datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.modules.appointments.models import Appointment
from app.modules.auth.models import Permission, Role, User
from app.modules.consultations.models import Consultation
from app.modules.patients.models import Patient
from app.modules.reports.router import router
from app.modules.staff.models import Staff
from app.shared.audit import read_audit_events
from app.shared.audit import record_audit


@pytest.fixture
def reports_api() -> Generator[tuple[TestClient, dict[str, str]], None, None]:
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
    reports_permission = Permission(key="reports:read", description="Read reports")
    audit_permission = Permission(key="audit:read", description="Read audit")
    admin_role = Role(name="Reports admin", description="Reports", permissions=[reports_permission, audit_permission])
    denied_role = Role(name="Reports denied", description="No reports", permissions=[])
    admin = User(email="admin@example.com", display_name="admin", password_hash="unused", roles=[admin_role])
    denied = User(email="denied@example.com", display_name="denied", password_hash="unused", roles=[denied_role])
    physician = Staff(full_name="Dr Example", position="Physician")
    patient_quy = Patient(identity_type="national_id", identity_number="Q-1", first_name="Ana", last_name="Quispe", birth_date=date(1990, 1, 1), sex="female", origin="Cusco", maternal_language="Quechua")
    patient_ayr = Patient(identity_type="national_id", identity_number="A-1", first_name="Luz", last_name="Mamani", birth_date=date(1991, 1, 1), sex="female", origin="Puno", maternal_language="Aymara")
    db.add_all([admin, denied, physician, patient_quy, patient_ayr])
    db.flush()
    first = Appointment(patient_id=patient_quy.id, physician_id=physician.id, starts_at=datetime(2030, 1, 2, 10, tzinfo=timezone.utc), reason="Control", status="scheduled")
    second = Appointment(patient_id=patient_ayr.id, physician_id=physician.id, starts_at=datetime(2030, 1, 3, 10, tzinfo=timezone.utc), reason="Control", status="cancelled")
    consultation = Consultation(patient_id=patient_quy.id, staff_id=physician.id, appointment_id=None, diagnosis="Cough", prescription=None, evolution=None, created_at=datetime(2030, 1, 2, 11, tzinfo=timezone.utc), updated_at=datetime(2030, 1, 2, 11, tzinfo=timezone.utc))
    db.add_all([first, second, consultation])
    db.commit()
    assert len(read_audit_events()) == 0
    tokens = {
        "admin": create_access_token(admin.id, ["reports:read", "audit:read"])[0],
        "denied": create_access_token(denied.id, [])[0],
    }
    db.close()
    record_audit(action="appointment_scheduled", resource="appointment:1", result="success", metadata={"phone": "secret"})
    record_audit(action="consultation_created", resource="consultation:1", result="success")

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, tokens
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_reports_reconcile_and_filter_by_language_and_period(reports_api):
    client, tokens = reports_api
    response = client.get("/reports/summary?from_date=2030-01-01&to_date=2030-01-31", headers=auth(tokens["admin"]))
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total_appointments"] == 2
    assert payload["scheduled_appointments"] == 1
    assert payload["cancelled_appointments"] == 1
    assert payload["total_consultations"] == 1
    assert payload["by_language"] == [{"language": "Quechua", "consultations": 1}]

    filtered = client.get("/reports/summary?language=Quechua", headers=auth(tokens["admin"]))
    assert filtered.status_code == 200
    assert filtered.json()["total_appointments"] == 1


def test_audit_requires_permission_paginates_and_masks_sensitive_values(reports_api):
    client, tokens = reports_api
    assert client.get("/audit").status_code == 401
    assert client.get("/audit", headers=auth(tokens["denied"])).status_code == 403
    assert client.get("/audit", headers={**auth(tokens["admin"]), "X-Audit-View-Key": "wrong"}).status_code == 403
    assert client.get("/audit?view_key=test-audit-view-key", headers=auth(tokens["admin"])).status_code == 403
    assert client.get("/audit", headers={**auth(tokens["denied"]), "X-Audit-View-Key": "test-audit-view-key"}).status_code == 403
    assert client.get("/audit", headers={**auth(tokens["admin"]), "X-Audit-View-Key": "test-audit-view-key"}).status_code == 200
    response = client.get("/audit?page=1&page_size=1", headers={**auth(tokens["admin"]), "X-Audit-View-Key": "test-audit-view-key"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert len(payload["items"]) == 1
    assert "secret" not in response.text
    assert ":***" in payload["items"][0]["resource"]
