from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.auth.models import Permission, Role, User


@pytest.fixture
def admin_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    db = session_factory()
    read_permission = Permission(key="users:read", description="Read users")
    permission = Permission(key="users:write", description="Manage users")
    deactivate_permission = Permission(key="users:deactivate", description="Deactivate users")
    role = Role(name="Administrator", description="Administrator", permissions=[read_permission, permission, deactivate_permission])
    administrative_role = Role(name="Administrative staff", description="Administrative staff")
    limited_role = Role(name="Limited", description="No user read access")
    admin = User(
        email="admin@example.com",
        display_name="Admin",
        password_hash=hash_password("admin-password"),
        roles=[role],
    )
    limited = User(email="limited@example.com", display_name="Limited", password_hash=hash_password("limited-password"), roles=[limited_role])
    db.add_all([admin, administrative_role, limited_role, limited])
    db.commit()
    db.refresh(admin)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, session_factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def admin_token(session_factory: sessionmaker[Session]) -> str:
    db = session_factory()
    admin = db.scalar(select(User).where(User.email == "admin@example.com"))
    assert admin is not None
    token, _ = create_access_token(admin.id, ["users:read", "users:write", "users:deactivate"])
    db.close()
    return token


def limited_token(session_factory: sessionmaker[Session]) -> str:
    db = session_factory()
    limited = db.scalar(select(User).where(User.email == "limited@example.com"))
    assert limited is not None
    token, _ = create_access_token(limited.id, [])
    db.close()
    return token


def test_user_administration_requires_permission(admin_client: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, session_factory = admin_client
    response = client.get("/users")
    assert response.status_code == 401

    response = client.get(
        "/users",
        headers={"Authorization": f"Bearer {limited_token(session_factory)}"},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have permission to perform this action."}


def test_admin_can_create_user_and_duplicate_is_rejected_without_extra_record(
    admin_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = admin_client
    headers = {"Authorization": f"Bearer {admin_token(session_factory)}"}
    payload = {
        "email": "nurse@example.com",
        "display_name": "Nurse Test",
        "password": "nurse-password",
        "role": "Administrative staff",
    }

    created = client.post("/users", json=payload, headers=headers)
    assert created.status_code == 201
    assert created.json()["email"] == "nurse@example.com"
    assert created.json()["roles"] == ["Administrative staff"]
    listed = client.get("/users", headers=headers)
    assert listed.status_code == 200
    assert [item["email"] for item in listed.json()["items"]] == ["admin@example.com", "nurse@example.com"]
    assert listed.json()["items"][0]["roles"] == ["Administrator"]
    assert listed.json()["items"][1]["roles"] == ["Administrative staff"]

    duplicate = client.post("/users", json=payload, headers=headers)
    assert duplicate.status_code == 409

    db = session_factory()
    assert db.scalar(select(User).where(User.email == "nurse@example.com")) is not None
    assert len(list(db.scalars(select(User).where(User.email == "nurse@example.com")))) == 1
    db.close()


def test_admin_can_deactivate_user_and_revoke_access(
    admin_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = admin_client
    headers = {"Authorization": f"Bearer {admin_token(session_factory)}"}
    created = client.post(
        "/users",
        json={
            "email": "inactive@example.com",
            "display_name": "Inactive",
            "password": "inactive-password",
            "role": "Administrative staff",
        },
        headers=headers,
    )
    user_id = created.json()["id"]

    deactivated = client.post(f"/users/{user_id}/deactivate", headers=headers)
    assert deactivated.status_code == 204

    db = session_factory()
    user = db.get(User, user_id)
    assert user is not None and user.status == "inactive"
    db.close()
