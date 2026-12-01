from pydantic import BaseModel, Field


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


class LoginResponse(BaseModel):
    user: UserSummary
