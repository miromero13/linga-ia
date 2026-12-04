"""Authentication business rules and rotating refresh sessions."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ...core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_password,
)
from ...core.config import settings
from ...shared.audit import record_audit
from .models import RefreshSession, User


class InvalidCredentialsError(Exception):
    """Raised for every invalid login case without account enumeration."""


class InvalidRefreshTokenError(Exception):
    """Raised when a refresh token is missing, expired or revoked."""


def user_permissions(user: User) -> list[str]:
    """Return unique stable permission keys granted through the user's roles."""

    return sorted({permission.key for role in user.roles for permission in role.permissions})


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify credentials and record successful or failed login events."""

    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        db.commit()
        record_audit(
            action="login_failure",
            resource="auth",
            result="invalid_credentials",
            metadata={"email": normalized_email},
        )
        raise InvalidCredentialsError

    if user.status != "active" or not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        db.commit()
        record_audit(
            action="login_failure",
            resource=f"user:{user.id}",
            result="inactive_user" if user.status != "active" else "invalid_credentials",
            actor_id=user.id,
        )
        raise InvalidCredentialsError

    user.failed_login_attempts = 0
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    record_audit(
        action="login_success",
        resource=f"user:{user.id}",
        result="success",
        actor_id=user.id,
    )
    db.refresh(user)
    return user


def issue_session(db: Session, user: User) -> tuple[str, str, int]:
    """Issue an access token and a new refresh-token family."""

    permissions = user_permissions(user)
    access_token, expires_in = create_access_token(user.id, permissions)
    refresh_token, token_hash = generate_refresh_token()
    session = RefreshSession(
        user_id=user.id,
        token_hash=token_hash,
        family_id=uuid.uuid4().hex,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
    )
    db.add(session)
    db.commit()
    return access_token, refresh_token, expires_in


def rotate_session(db: Session, raw_refresh_token: str) -> tuple[User, str, str, int]:
    """Rotate a refresh token and revoke its predecessor."""

    token_hash = hash_refresh_token(raw_refresh_token)
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    if session is None:
        raise InvalidRefreshTokenError

    now = datetime.now(timezone.utc)
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if session.revoked_at is not None:
        db.execute(
            update(RefreshSession)
            .where(RefreshSession.family_id == session.family_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise InvalidRefreshTokenError
    if expires_at <= now:
        session.revoked_at = now
        db.commit()
        raise InvalidRefreshTokenError

    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        session.revoked_at = now
        db.commit()
        raise InvalidRefreshTokenError

    session.revoked_at = now
    access_token, expires_in = create_access_token(user.id, user_permissions(user))
    new_refresh_token, new_hash = generate_refresh_token()
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=new_hash,
            family_id=session.family_id,
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    return user, access_token, new_refresh_token, expires_in


def revoke_refresh_family(db: Session, raw_refresh_token: str) -> int | None:
    """Revoke every token in the family represented by the cookie token."""

    session = db.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(raw_refresh_token))
    )
    if session is not None:
        actor_id = session.user_id
        db.execute(
            update(RefreshSession)
            .where(RefreshSession.family_id == session.family_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        db.commit()
        return actor_id
    return None
