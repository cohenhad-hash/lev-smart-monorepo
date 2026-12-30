from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=1, max_length=1024)


class UserSummary(BaseModel):
    id: str
    email: str
    role: str


class LoginResponse(BaseModel):
    user: UserSummary
    requiresTwoFactor: bool = False
    message: str | None = None
    accessToken: str | None = None


class ProfileResponse(BaseModel):
    id: str
    email: EmailStr
    fullName: str
    role: str
    isLocked: bool
    twoFactorEnabled: bool
    createdAt: datetime


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    fullName: str = Field(min_length=1, max_length=120)


class ProfileEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    newEmail: EmailStr


class ProfileEmailVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class Verify2FARequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    code: str = Field(min_length=4, max_length=10)
