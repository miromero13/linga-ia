"""Authentication transport boundary."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.dependencies import get_current_user
from ...db.session import get_db
from .models import User
from .schemas import AuthUser, CurrentUserResponse, LoginRequest, TokenResponse
from .service import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    authenticate_user,
    issue_session,
    revoke_refresh_family,
    rotate_session,
    user_permissions,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def serialize_user(user: User) -> AuthUser:
    """Return a safe user contract with stable role and permission keys."""

    return AuthUser(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        status=user.status,
        roles=sorted(role.name for role in user.roles),
        permissions=user_permissions(user),
    )


def _refresh_cookie_samesite() -> str:
    return "none" if settings.secure_cookies else "lax"


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.secure_cookies,
        samesite=_refresh_cookie_samesite(),
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path="/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.refresh_cookie_name,
        path="/auth",
        secure=settings.secure_cookies,
        samesite=_refresh_cookie_samesite(),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a user and issue access plus HttpOnly refresh credentials."""

    try:
        user = authenticate_user(db, payload.email, payload.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        ) from exc

    access_token, refresh_token, expires_in = issue_session(db, user)
    set_refresh_cookie(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=serialize_user(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Rotate the refresh cookie and return a new short-lived access token."""

    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session required.")
    try:
        user, access_token, refresh_token, expires_in = rotate_session(db, raw_token)
    except InvalidRefreshTokenError:
        invalid_response = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Invalid refresh session."},
        )
        clear_refresh_cookie(invalid_response)
        return invalid_response

    set_refresh_cookie(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=serialize_user(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> None:
    """Revoke the refresh-token family and clear the browser cookie."""

    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if raw_token:
        actor_id = revoke_refresh_family(db, raw_token)
        if actor_id is not None:
            # Local import avoids coupling auth module initialization to the
            # optional translator metadata schema (which may not exist yet).
            from ..translator.service import revoke_actor_contexts

            revoke_actor_contexts(db, actor_id)
    clear_refresh_cookie(response)


@router.get("/me", response_model=CurrentUserResponse)
def current_user(user: User = Depends(get_current_user)) -> CurrentUserResponse:
    """Return the authenticated user and authoritative permissions."""

    result = CurrentUserResponse(
        **serialize_user(user).model_dump(),
        last_login_at=user.last_login_at,
    )
    return result
