from collections.abc import Generator
from datetime import date, datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.modules.appointments.models import Appointment
from app.modules.auth.models import Permission, Role, User
from app.modules.consultations.models import Consultation  # noqa: F401 — register appointment relationship target
from app.modules.patients.models import Patient
from app.modules.staff.models import Staff
from app.modules.translator.models import TranslatorCall, TranslatorContext
from app.modules.translator.router import router
from app.modules.translator.service import authorized


@pytest.fixture
def translator_api(monkeypatch) -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, str]], None, None]:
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
    users = [
        User(email="admin@example.com", display_name="Admin", password_hash="unused", roles=[Role(name="Administrative staff", description="Admin staff")]),
        User(email="other@example.com", display_name="Other", password_hash="unused", roles=[Role(name="Physician", description="Physician")]),
        User(email="administrator@example.com", display_name="Administrator", password_hash="unused", roles=[Role(name="Administrator", description="Administrator")]),
        User(email="patient@example.com", display_name="Patient", password_hash="unused", roles=[Role(name="Patient", description="Patient")]),
    ]
    db.add_all(users)
    db.commit()
    tokens = {}
    ids = {}
    for user in users:
        db.refresh(user)
        tokens[user.display_name] = create_access_token(user.id, [])[0]
        ids[user.display_name] = user.id
    nurse_permission = Permission(key="vitals:write", description="Write vitals")
    nurse_role = Role(name="Nurse", description="Nurse", permissions=[nurse_permission])
    nurse = User(email="nurse@example.com", display_name="Nurse", password_hash="unused", roles=[nurse_role])
    db.add(nurse)
    db.commit()
    db.refresh(nurse)
    tokens["Nurse"] = create_access_token(nurse.id, ["vitals:write"])[0]
    ids["Nurse"] = nurse.id
    for user in users:
        if user.display_name in {"Administrator", "Patient"}:
            tokens[user.display_name] = create_access_token(user.id, [])[0]
            ids[user.display_name] = user.id
    db.close()
    previous_key = settings.openai_api_key
    previous_valid = settings.translator_configuration_valid
    object.__setattr__(settings, "openai_api_key", "test-key")
    object.__setattr__(settings, "translator_configuration_valid", True)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory, {**tokens, "admin_id": str(ids["Admin"]), "administrator_id": str(ids["Administrator"]), "nurse_id": str(ids["Nurse"])}
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    object.__setattr__(settings, "openai_api_key", previous_key)
    object.__setattr__(settings, "translator_configuration_valid", previous_valid)


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_standalone_context_lifecycle_and_revalidation(translator_api):
    client, factory, tokens = translator_api
    created = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=headers(tokens["Admin"]))
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["context"]["patient_language"] == {"code": "qu", "label": "Quechua"}
    assert "patient" not in body["context"]
    assert len(body["owner_token"]) >= 32
    context_id = body["context"]["id"]
    db = factory()
    context = db.get(TranslatorContext, context_id)
    assert context is not None and context.patient_id is None and context.appointment_id is None
    assert authorized(db, db.get(User, int(tokens["admin_id"])), context)
    db.close()
    assert client.get(f"/translator/contexts/{context_id}", headers=headers(tokens["Admin"])).status_code == 200
    revoked = client.post(f"/translator/contexts/{context_id}/revoke", json={"owner_token": body["owner_token"]}, headers=headers(tokens["Admin"]))
    assert revoked.status_code == 204
    assert client.get(f"/translator/contexts/{context_id}", headers=headers(tokens["Admin"])).status_code == 410


def test_administrator_standalone_call_lifecycle(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Administrator"])
    created = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth)
    assert created.status_code == 200, created.text
    context_id = created.json()["context"]["id"]
    assert client.get(f"/translator/contexts/{context_id}", headers=auth).status_code == 200
    heartbeat = client.post(f"/translator/contexts/{context_id}/heartbeat", json={"owner_token": created.json()["owner_token"]}, headers=auth)
    assert heartbeat.status_code == 200

    class ProviderResponse:
        text = "answer-sdp"
        headers = {"Location": "/v1/realtime/calls/rtc_test_call"}
        def raise_for_status(self): pass
        def close(self): pass

    monkeypatch.setattr("app.modules.translator.router.requests.post", lambda *args, **kwargs: ProviderResponse())
    monkeypatch.setattr("app.modules.translator.service.remote_close", lambda call_id: call_id == "rtc_test_call")
    call = client.post(f"/translator/contexts/{context_id}/calls", json={"speaker": "patient", "sdp_offer": "offer-sdp"}, headers=auth)
    assert call.status_code == 200, call.text
    assert call.json()["call_id"] == "rtc_test_call"
    assert client.post(f"/translator/contexts/{context_id}/calls/rtc_test_call/close", json={}, headers=auth).status_code == 204
    db = factory()
    assert db.scalar(select(TranslatorCall).where(TranslatorCall.provider_call_id == "rtc_test_call")).status == "closed"
    db.close()


def test_administrator_role_removal_revalidates_context_and_call_admission(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Administrator"])
    created = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Aymara"}, headers=auth)
    assert created.status_code == 200
    context_id = created.json()["context"]["id"]
    db = factory()
    user = db.get(User, int(tokens["administrator_id"]))
    user.roles.clear()
    db.commit()
    db.close()
    provider = monkeypatch.setattr("app.modules.translator.router.requests.post", lambda *args, **kwargs: pytest.fail("provider must not be called after role removal"))
    assert client.get(f"/translator/contexts/{context_id}", headers=auth).status_code == 410
    denied = client.post(f"/translator/contexts/{context_id}/calls", json={"speaker": "patient", "sdp_offer": "offer-sdp"}, headers=auth)
    assert denied.status_code == 410
    assert provider is None


def test_standalone_context_denies_other_roles_and_spanish(translator_api):
    client, factory, tokens = translator_api
    payload = {"workflow": "standalone", "patient_language": "Aymara"}
    for role in ("Other", "Nurse", "Patient"):
        denied = client.post("/translator/contexts", json=payload, headers=headers(tokens[role]))
        assert denied.status_code == 403
    spanish = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Spanish"}, headers=headers(tokens["Admin"]))
    assert spanish.status_code == 409
    assert client.post("/translator/contexts", json={"workflow": "standalone"}, headers=headers(tokens["Admin"])).status_code == 422
    db = factory()
    assert db.scalar(select(TranslatorContext)) is None
    db.close()


def test_clinical_context_authorization_and_response_shape_are_preserved(translator_api):
    client, factory, tokens = translator_api
    db = factory()
    nurse = db.get(User, int(tokens["nurse_id"]))
    patient = Patient(identity_type="national_id", identity_number="CL-1", first_name="Ana", last_name="Quispe", birth_date=date(1990, 2, 3), sex="female", origin="Puno", maternal_language="Quechua")
    staff = Staff(user_id=nurse.id, full_name="Nurse Example", position="Nurse")
    db.add_all([patient, staff])
    db.flush()
    appointment = Appointment(patient_id=patient.id, nurse_id=staff.id, physician_id=staff.id, starts_at=datetime(2030, 1, 2, 10, tzinfo=timezone.utc), reason="Vitals", status="scheduled")
    db.add(appointment)
    db.commit()
    patient_id, appointment_id = patient.id, appointment.id
    db.close()

    response = client.post("/translator/contexts", json={"workflow": "vitals", "patient_id": patient_id, "appointment_id": appointment_id}, headers=headers(tokens["Nurse"]))
    assert response.status_code == 200, response.text
    context_data = response.json()["context"]
    assert context_data["patient"] == {"id": patient_id, "display_name": "Ana Quispe"}
    assert context_data["patient_language"] == {"code": "qu", "label": "Quechua"}
    assert context_data["professional_language"] == {"code": "es-BO", "label": "Castellano"}
    assert set(context_data) == {"id", "patient", "patient_language", "professional_language", "expires_at", "lease_seconds"}
    db = factory()
    context = db.get(TranslatorContext, context_data["id"])
    nurse = db.get(User, int(tokens["nurse_id"]))
    assert context is not None and authorized(db, nurse, context)
    db.close()


def test_unconfirmed_call_without_provider_id_does_not_deadlock_next_call(translator_api, monkeypatch):
    client, factory, tokens = translator_api
    auth = headers(tokens["Administrator"])
    created = client.post("/translator/contexts", json={"workflow": "standalone", "patient_language": "Quechua"}, headers=auth)
    assert created.status_code == 200
    context_id = created.json()["context"]["id"]

    # Simulate a previous failed call stuck as unconfirmed with no provider_call_id.
    now = datetime.now(timezone.utc)
    db = factory()
    db.add(TranslatorCall(id="stuck-1", context_id=context_id, actor_id=int(tokens["administrator_id"]), provider_call_id=None, status="unconfirmed", started_at=now, last_activity_at=now, close_confirmed=False))
    db.commit()
    db.close()

    class ProviderResponse:
        text = "answer-sdp"
        headers = {"Location": "/v1/realtime/calls/rtc_recovered"}
        def raise_for_status(self): pass
        def close(self): pass

    monkeypatch.setattr("app.modules.translator.router.requests.post", lambda *args, **kwargs: ProviderResponse())
    monkeypatch.setattr("app.modules.translator.service.remote_close", lambda call_id: call_id == "rtc_recovered")
    call = client.post(f"/translator/contexts/{context_id}/calls", json={"speaker": "patient", "sdp_offer": "offer-sdp"}, headers=auth)
    assert call.status_code == 200, call.text
    assert call.json()["call_id"] == "rtc_recovered"

    # A genuinely active call on the same context must still return 429.
    concurrent = client.post(f"/translator/contexts/{context_id}/calls", json={"speaker": "patient", "sdp_offer": "offer-sdp"}, headers=auth)
    assert concurrent.status_code == 429

    db = factory()
    assert db.get(TranslatorCall, "stuck-1").status == "failed"
    db.close()
