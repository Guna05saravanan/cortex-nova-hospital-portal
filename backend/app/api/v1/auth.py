import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user, verify_csrf
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    sha256_token,
    verify_password,
)
from app.db.session import get_db
from app.models.audit import AuditAction, RecordAccessLog
from app.models.auth import RefreshToken
from app.models.hospital import Hospital
from app.models.user import StaffProfile, User, UserRole
from app.schemas.auth import LoginRequest, RegisterRequest, StaffProfileOut, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["Authentication"])
limiter = Limiter(key_func=get_remote_address)


def serialize_user(user: User) -> UserOut:
    profile = user.staff_profile
    profile_out = None
    if profile is not None:
        profile_out = StaffProfileOut(
            assigned_hospital_id=profile.assigned_hospital_id,
            hospital_name=profile.hospital.hospital_name if profile.hospital else None,
            department=profile.department,
            designation=profile.designation,
            phone_number=profile.phone_number,
            medical_license_number=profile.medical_license_number,
        )
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        employee_id=user.employee_id,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        staff_profile=profile_out,
    )


def _issue_session_tokens(
    *,
    response: Response,
    db: Session,
    user: User,
    ip_address: str | None,
    user_agent: str | None,
) -> TokenResponse:
    settings = get_settings()
    hospital_id = user.staff_profile.assigned_hospital_id if user.staff_profile else None
    access_token = create_access_token(
        user_id=user.id,
        role=user.role.value,
        hospital_id=hospital_id,
    )

    raw_refresh = generate_opaque_token(48)
    csrf_token = generate_opaque_token(24)
    jti = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=sha256_token(raw_refresh),
            jti=jti,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:255] or None,
        )
    )

    max_age = settings.refresh_token_expire_days * 86400
    response.set_cookie(
        key="refresh_token",
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )

    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        csrf_token=csrf_token,
        user=serialize_user(user),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit(lambda: get_settings().login_rate_limit)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.email == payload.email.strip().lower())
        .first()
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your Chief Doctor.",
        )

    ip = get_client_ip(request)
    user.last_login_at = datetime.now(timezone.utc)
    token_resp = _issue_session_tokens(
        response=response,
        db=db,
        user=user,
        ip_address=ip,
        user_agent=request.headers.get("User-Agent"),
    )
    db.add(
        RecordAccessLog(
            user_id=user.id,
            action=AuditAction.LOGIN,
            ip_address=ip,
            details={"role": user.role.value},
        )
    )
    db.commit()
    return token_resp


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().login_rate_limit)
def register_staff(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Self-registration for Doctor and Nurse accounts (Chief Doctor requires admin creation)."""
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    emp_id = (payload.employee_id or "").strip() or f"EMP-{uuid.uuid4().hex[:6].upper()}"
    if db.query(User).filter(User.employee_id == emp_id).first():
        raise HTTPException(status_code=409, detail="Employee ID is already registered")

    hospital = db.query(Hospital).first()
    if hospital is None:
        hospital = Hospital(
            hospital_name="Cortex Nova General Hospital",
            hospital_code="CNH-MAIN",
        )
        db.add(hospital)
        db.flush()

    role_enum = UserRole(payload.role)
    designation = (payload.designation or "").strip() or (
        "Attending Physician" if role_enum == UserRole.DOCTOR else "Registered Nurse"
    )

    new_user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=role_enum,
        employee_id=emp_id,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(new_user)
    db.flush()

    db.add(
        StaffProfile(
            user_id=new_user.id,
            assigned_hospital_id=hospital.id,
            department=payload.department.strip(),
            designation=designation,
            medical_license_number=payload.medical_license_number,
        )
    )

    ip = get_client_ip(request)
    created_user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == new_user.id)
        .first()
    )
    token_resp = _issue_session_tokens(
        response=response,
        db=db,
        user=created_user,
        ip_address=ip,
        user_agent=request.headers.get("User-Agent"),
    )
    db.add(
        RecordAccessLog(
            user_id=new_user.id,
            action=AuditAction.STAFF_UPDATE,
            ip_address=ip,
            details={"operation": "self_register", "role": role_enum.value},
        )
    )
    db.commit()
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(lambda: get_settings().login_rate_limit)
def refresh_session(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias="refresh_token"),
    _csrf: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")

    token_digest = sha256_token(refresh_token)
    stored = db.query(RefreshToken).filter(RefreshToken.token_hash == token_digest).first()
    now = datetime.now(timezone.utc)

    if stored is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if stored.revoked_at is not None:
        # Refresh token reuse detected -> revoke all active tokens for this user
        db.query(RefreshToken).filter(
            RefreshToken.user_id == stored.user_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked due to token reuse")

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == stored.user_id, User.is_active.is_(True))
        .first()
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found")

    stored.revoked_at = now
    new_resp = _issue_session_tokens(
        response=response,
        db=db,
        user=user,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    db.commit()
    return new_resp


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias="refresh_token"),
    _csrf: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if refresh_token:
        token_digest = sha256_token(refresh_token)
        stored = db.query(RefreshToken).filter(RefreshToken.token_hash == token_digest).first()
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            db.add(
                RecordAccessLog(
                    user_id=stored.user_id,
                    action=AuditAction.LOGOUT,
                    ip_address=get_client_ip(request),
                )
            )
            db.commit()

    response.delete_cookie("refresh_token", path="/api/v1/auth")
    response.delete_cookie("csrf_token", path="/")
    return {"status": "logged_out"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return serialize_user(current_user)
