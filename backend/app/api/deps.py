import uuid
from collections.abc import Callable
from datetime import datetime, timezone

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.security import constant_time_equals, decode_access_token, sha256_token
from app.db.session import get_db
from app.models.clinical_record import Device
from app.models.user import StaffProfile, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        ) from exc

    user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == user_id)
        .first()
    )
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or not found",
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current_user

    return _checker


def verify_csrf(
    request: Request,
    csrf_cookie: str | None = Cookie(default=None, alias="csrf_token"),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    """Enforce double-submit CSRF verification for cookie-authenticated state-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    is_cookie_auth_route = request.url.path.endswith(("/auth/refresh", "/auth/logout"))
    has_bearer = request.headers.get("Authorization", "").lower().startswith("bearer ")
    if has_bearer and not is_cookie_auth_route:
        return
    has_refresh_cookie = "refresh_token" in request.cookies
    if not has_refresh_cookie and not csrf_cookie and not is_cookie_auth_route:
        return
    if not csrf_cookie or not csrf_header or not constant_time_equals(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing or invalid",
        )


def get_current_device(
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Device:
    raw_token = (x_device_token or "").strip()
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization[7:].strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing device authentication token",
        )
    token_digest = sha256_token(raw_token)
    device = db.query(Device).filter(Device.token_hash == token_digest, Device.is_active.is_(True)).first()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive device credentials",
        )
    device.last_seen_at = datetime.now(timezone.utc)
    return device
