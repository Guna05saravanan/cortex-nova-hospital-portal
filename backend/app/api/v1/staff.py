import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, require_roles, verify_csrf
from app.api.v1.auth import serialize_user
from app.core.security import hash_password
from app.db.session import get_db
from app.models.audit import AuditAction, RecordAccessLog
from app.models.hospital import Hospital
from app.models.user import StaffProfile, User, UserRole
from app.schemas.auth import StaffCreateRequest, StaffUpdateRequest, UserOut

router = APIRouter(prefix="/staff", tags=["Staff Management"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff_member(
    request: Request,
    payload: StaffCreateRequest,
    current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    _csrf: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> UserOut:
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered")
    if db.query(User).filter(User.employee_id == payload.employee_id.strip()).first():
        raise HTTPException(status_code=409, detail="Employee ID is already registered")

    hospital_id = payload.assigned_hospital_id or (
        current_user.staff_profile.assigned_hospital_id if current_user.staff_profile else None
    )
    if hospital_id is None:
        hospital = db.query(Hospital).first()
        if hospital is None:
            raise HTTPException(status_code=400, detail="No hospital configured")
        hospital_id = hospital.id
    elif db.query(Hospital).filter(Hospital.id == hospital_id).first() is None:
        raise HTTPException(status_code=404, detail="Assigned hospital not found")

    new_user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        employee_id=payload.employee_id.strip(),
        is_active=True,
    )
    db.add(new_user)
    db.flush()

    db.add(
        StaffProfile(
            user_id=new_user.id,
            assigned_hospital_id=hospital_id,
            department=payload.department.strip(),
            designation=payload.designation.strip(),
            phone_number=payload.phone_number,
            medical_license_number=payload.medical_license_number,
        )
    )
    db.add(
        RecordAccessLog(
            user_id=current_user.id,
            action=AuditAction.STAFF_UPDATE,
            ip_address=get_client_ip(request),
            details={"operation": "create", "target_employee_id": new_user.employee_id, "role": new_user.role.value},
        )
    )
    db.commit()

    created = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == new_user.id)
        .first()
    )
    return serialize_user(created)


@router.get("", response_model=list[UserOut])
def list_staff_members(
    _current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .order_by(User.created_at.desc())
        .all()
    )
    return [serialize_user(u) for u in users]


@router.get("/{staff_id}", response_model=UserOut)
def get_staff_member(
    staff_id: uuid.UUID,
    _current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == staff_id)
        .first()
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return serialize_user(user)


@router.patch("/{staff_id}", response_model=UserOut)
def update_staff_member(
    request: Request,
    staff_id: uuid.UUID,
    payload: StaffUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    _csrf: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> UserOut:
    user = (
        db.query(User)
        .options(joinedload(User.staff_profile).joinedload(StaffProfile.hospital))
        .filter(User.id == staff_id)
        .first()
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        if user.id == current_user.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="Cannot deactivate your own account")
        user.is_active = payload.is_active

    if user.staff_profile is not None:
        if payload.department is not None:
            user.staff_profile.department = payload.department.strip()
        if payload.designation is not None:
            user.staff_profile.designation = payload.designation.strip()
        if payload.phone_number is not None:
            user.staff_profile.phone_number = payload.phone_number
        if payload.medical_license_number is not None:
            user.staff_profile.medical_license_number = payload.medical_license_number

    db.add(
        RecordAccessLog(
            user_id=current_user.id,
            action=AuditAction.STAFF_UPDATE,
            ip_address=get_client_ip(request),
            details={"operation": "update", "target_user_id": str(user.id)},
        )
    )
    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.delete("/{staff_id}", status_code=status.HTTP_200_OK)
def deactivate_staff_member(
    request: Request,
    staff_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    _csrf: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.query(User).filter(User.id == staff_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    user.is_active = False
    db.add(
        RecordAccessLog(
            user_id=current_user.id,
            action=AuditAction.STAFF_UPDATE,
            ip_address=get_client_ip(request),
            details={"operation": "deactivate", "target_user_id": str(user.id)},
        )
    )
    db.commit()
    return {"status": "deactivated", "staff_id": str(user.id)}
