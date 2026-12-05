from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.modules.auth.models import Permission, Role, User
from app.modules.staff.models import Staff
from app.modules.staff.router import router
from app.shared.audit import read_audit_events


@pytest.fixture
def staff_api() -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, str]], None, None]:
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
    read, write = Permission(key="staff:read", description="Read staff"), Permission(key="staff:write", description="Write staff")
    admin_role = Role(name="Staff admin", description="Staff administration", permissions=[read, write])
    reader_role = Role(name="Staff reader", description="Staff reading", permissions=[read])
    denied_role = Role(name="Denied", description="No staff access")
    physician_role = Role(name="Physician", description="Physician")
    nurse_role = Role(name="Nurse", description="Nurse")
    users = [User(email=f"{name}@example.com", display_name=name, password_hash=hash_password("password"), roles=[role]) for name, role in (("admin", admin_role), ("reader", reader_role), ("denied", denied_role))]
    db.add_all([*users, physician_role, nurse_role])
    db.commit()
    tokens = {}
    for user in users:
        db.refresh(user)
        permissions = [permission.key for role in user.roles for permission in role.permissions]
        tokens[user.display_name] = create_access_token(user.id, permissions)[0]
    db.close()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory, tokens
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_staff_routes_enforce_permissions(staff_api):
    client, _, tokens = staff_api
    assert client.get("/staff").status_code == 401
    assert client.get("/staff", headers=auth(tokens["reader"])).status_code == 200
    assert client.post("/staff", json={"email": "reader-new@example.com", "password": "password", "role": "Nurse", "full_name": "A", "position": "Nurse"}, headers=auth(tokens["reader"])).status_code == 403
    assert client.get("/staff", headers=auth(tokens["denied"])).status_code == 403


def test_staff_create_edit_search_and_deactivate(staff_api):
    client, factory, tokens = staff_api
    headers = auth(tokens["admin"])
    created = client.post("/staff", json={"email": "ana@example.com", "password": "password", "role": "Nurse", "full_name": "Ana Example", "position": "Nurse", "specialty": "Pediatrics"}, headers=headers)
    assert created.status_code == 201, created.text
    staff_id = created.json()["id"]
    edited = client.patch(f"/staff/{staff_id}", json={"position": "Senior nurse"}, headers=headers)
    assert edited.status_code == 200 and edited.json()["position"] == "Senior nurse"
    assert client.get("/staff?search=Ana", headers=auth(tokens["reader"])).json()["total"] == 1
    deactivated = client.post(f"/staff/{staff_id}/deactivate", headers=headers)
    assert deactivated.status_code == 200 and deactivated.json()["status"] == "inactive"
    db = factory()
    assert db.get(Staff, staff_id) is not None
    assert len(read_audit_events()) == 4
    db.close()


def test_duplicate_user_link_and_forbidden_write_preserve_data(staff_api):
    client, factory, tokens = staff_api
    db = factory()
    linked_user = db.scalar(select(User).where(User.email == "reader@example.com"))
    assert linked_user is not None
    linked_user_id = linked_user.id
    db.close()
    headers = auth(tokens["admin"])
    first = client.post("/staff", json={"email": "reader-new@example.com", "password": "password", "role": "Nurse", "full_name": "Reader One", "position": "Nurse"}, headers=headers)
    assert first.status_code == 201
    duplicate = client.post("/staff", json={"email": "reader-new@example.com", "password": "password", "role": "Physician", "full_name": "Reader Two", "position": "Doctor"}, headers=headers)
    assert duplicate.status_code == 409
    staff_id = first.json()["id"]
    rejected = client.patch(f"/staff/{staff_id}", json={"full_name": "Mutated"}, headers=auth(tokens["reader"]))
    assert rejected.status_code == 403
    rejected_create = client.post("/staff", json={"email": "forbidden@example.com", "password": "password", "role": "Nurse", "full_name": "Forbidden", "position": "Nurse"}, headers=auth(tokens["reader"]))
    assert rejected_create.status_code == 403
    db = factory()
    records = list(db.scalars(select(Staff)).all())
    assert len(records) == 1 and records[0].full_name == "Reader One"
    assert len(read_audit_events()) == 2
    db.close()


def test_list_staff_excludes_administrative_staff(staff_api):
    client, factory, tokens = staff_api
    headers = auth(tokens["admin"])
    assert (
        client.post(
            "/staff",
            json={"email": "doc@example.com", "password": "password", "role": "Physician", "full_name": "Dr. Uno", "position": "Médico"},
            headers=headers,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/staff",
            json={"email": "nurse@example.com", "password": "password", "role": "Nurse", "full_name": "Enf. Dos", "position": "Enfermera"},
            headers=headers,
        ).status_code
        == 201
    )

    db = factory()
    admin_staff_role = Role(name="Administrative staff", description="Administrative staff")
    admin_staff_user = User(
        email="valeria@example.com",
        display_name="Valeria Quispe",
        password_hash=hash_password("password"),
        roles=[admin_staff_role],
    )
    db.add_all([admin_staff_role, admin_staff_user])
    db.flush()
    db.add(Staff(user_id=admin_staff_user.id, full_name="Valeria Quispe", position="Personal administrativo", specialty="Admisión"))
    db.commit()
    db.close()

    response = client.get("/staff", headers=auth(tokens["reader"]))
    assert response.status_code == 200
    payload = response.json()
    names = [item["full_name"] for item in payload["items"]]
    assert payload["total"] == 2
    assert names == ["Dr. Uno", "Enf. Dos"]
    assert "Valeria Quispe" not in names
