"""FastAPI dependencies for authentication and backend-authoritative permissions."""

from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, WebSocket, WebSocketException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..modules.auth.models import User
from ..modules.auth.service import user_permissions
from .security import decode_access_token


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve an active user from a valid short-lived bearer token."""

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (ValueError, KeyError, jwt.InvalidTokenError) as exc:
        raise unauthorized from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.status != "active":
        raise unauthorized
    return user


def require_permission(permission: str) -> Callable:
    """Build a dependency that enforces one stable permission key."""

    def permission_dependency(user: User = Depends(get_current_user)) -> User:
        if permission not in user_permissions(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return permission_dependency


def get_current_websocket_user(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> User:
    """Resolve an active user from a WebSocket bearer token."""

    token = websocket.query_params.get("access_token")
    authorization = websocket.headers.get("authorization", "")
    if not token and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        raise WebSocketException(code=1008, reason="Authentication required.")

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (ValueError, KeyError, jwt.InvalidTokenError) as exc:
        raise WebSocketException(code=1008, reason="Authentication required.") from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.status != "active":
        raise WebSocketException(code=1008, reason="Authentication required.")
    return user


def require_websocket_permission(permission: str) -> Callable:
    """Build a dependency that enforces one permission during a WebSocket handshake."""

    def permission_dependency(
        user: User = Depends(get_current_websocket_user),
    ) -> User:
        if permission not in user_permissions(user):
            raise WebSocketException(code=1008, reason="Permission denied.")
        return user

    return permission_dependency
