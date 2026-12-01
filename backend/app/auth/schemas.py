from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["user", "student", "lecturer", "admin"]


class RegistrationRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    fullName: str = Field(min_length=1, max_length=120, pattern=r".*\S.*")


class RegisteredUser(BaseModel):
    id: str
    email: EmailStr
    fullName: str
    role: RoleType
    isLocked: bool
    twoFactorEnabled: bool
    createdAt: datetime


class RoleAssignmentRequest(BaseModel):
    userId: UUID
    role: RoleType


class RoleAssignmentResponse(BaseModel):
    id: str
    email: str
    fullName: str
    role: RoleType
    isLocked: bool
    twoFactorEnabled: bool
    createdAt: datetime