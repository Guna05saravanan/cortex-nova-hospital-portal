import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.user import UserRole


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["DOCTOR", "NURSE"] = "DOCTOR"
    employee_id: str | None = Field(default=None, max_length=64)
    department: str = Field(default="Emergency Medicine", min_length=2, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    medical_license_number: str | None = Field(default=None, max_length=80)


class StaffProfileOut(BaseModel):
    assigned_hospital_id: uuid.UUID
    hospital_name: str | None = None
    department: str
    designation: str
    phone_number: str | None = None
    medical_license_number: str | None = None


class UserOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole
    employee_id: str
    is_active: bool
    last_login_at: datetime | None = None
    staff_profile: StaffProfileOut | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    csrf_token: str
    user: UserOut


class StaffCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole
    employee_id: str = Field(..., min_length=2, max_length=64)
    department: str = Field(..., min_length=2, max_length=120)
    designation: str = Field(..., min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=40)
    medical_license_number: str | None = Field(default=None, max_length=80)
    assigned_hospital_id: uuid.UUID | None = None


class StaffUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: UserRole | None = None
    is_active: bool | None = None
    department: str | None = Field(default=None, min_length=2, max_length=120)
    designation: str | None = Field(default=None, min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=40)
    medical_license_number: str | None = Field(default=None, max_length=80)
