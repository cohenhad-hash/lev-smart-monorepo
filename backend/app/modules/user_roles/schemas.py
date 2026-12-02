from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

UserRole = Literal["user", "student", "lecturer", "admin"]


class UserRecord(BaseModel):
    id: UUID
    email: str
    password_hash: str = Field(alias="passwordHash", repr=False)
    full_name: str = Field(alias="fullName")
    role: UserRole
    is_locked: bool = Field(alias="isLocked", default=False)
    two_factor_enabled: bool = Field(alias="twoFactorEnabled", default=False)
    failed_attempts: int = Field(default=0, ge=0)
    lockout_until: datetime | None = None
    created_at: datetime = Field(alias="createdAt")


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str = Field(alias="fullName")
    role: UserRole
    is_locked: bool = Field(alias="isLocked")
    two_factor_enabled: bool = Field(alias="twoFactorEnabled")
    created_at: datetime = Field(alias="createdAt")


class RoleChangeLog(BaseModel):
    id: int
    admin_id: UUID
    target_user_id: UUID
    old_role: UserRole
    new_role: UserRole
    changed_at: datetime
