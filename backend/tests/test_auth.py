from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.auth.models import RefreshSession, User
from app.shared.audit import read_audit_events


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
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

    app.dependency_overrides[get_db] = override_get_db
    app.state.test_session_factory = session_factory
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    del app.state.test_session_factory
    Base.metadata.drop_all(engine)


def seed_user(*, status: str = "active") -> None:
    db = app.state.test_session_factory()
    db.add(
        User(
            email="doctor@example.com",
            display_name="Dr. Test",
            password_hash=hash_password("correct-password"),
            status=status,
        )
    )
    db.commit()
    db.close()


def test_login_rejects_unknown_user_without_leaking_account_state(client: TestClient) -> None:
    response = client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password."}


def test_login_refresh_and_logout_rotate_and_revoke_session(client: TestClient) -> None:
    seed_user()

    login = client.post(
        "/auth/login",
        json={"email": "doctor@example.com", "password": "correct-password"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["user"]["email"] == "doctor@example.com"
    first_access_token = login.json()["access_token"]
    assert "lingaia_refresh_token" in client.cookies

    refresh = client.post("/auth/refresh")
    assert refresh.status_code == 200
    assert refresh.json()["access_token"] != first_access_token

    me = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {refresh.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["display_name"] == "Dr. Test"

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert client.post("/auth/refresh").status_code == 401


def test_refresh_token_reuse_revokes_the_token_family(client: TestClient) -> None:
    seed_user()
    login = client.post(
        "/auth/login",
        json={"email": "doctor@example.com", "password": "correct-password"},
    )
    first_refresh = client.cookies.get("lingaia_refresh_token")
    assert first_refresh

    rotated = client.post("/auth/refresh")
    assert rotated.status_code == 200
    client.cookies.set(
        "lingaia_refresh_token",
        first_refresh,
        domain="testserver.local",
        path="/auth",
    )

    reused = client.post("/auth/refresh")
    assert reused.status_code == 401
    assert 'lingaia_refresh_token=""' in reused.headers.get("set-cookie", "")


def test_inactive_user_cannot_login_and_failure_is_audited(client: TestClient) -> None:
    seed_user(status="inactive")

    response = client.post(
        "/auth/login",
        json={"email": "doctor@example.com", "password": "correct-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password."}
    events = read_audit_events()
    event = next((item for item in events if item.action == "login_failure"), None)
    db = app.state.test_session_factory()
    user = db.scalar(select(User).where(User.email == "doctor@example.com"))
    assert event is not None
    assert event.result == "inactive_user"
    assert user is not None and user.failed_login_attempts == 1
    db.close()
