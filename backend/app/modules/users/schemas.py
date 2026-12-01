from typing import Literal

from pydantic import BaseModel


RoleName = Literal[
    "student",
    "lecturer",
    "ta",
    "admin",
    "סטודנט",
    "מרצה",
    "מתרגל",
    "אדמין",
]


class RoleUpdateRequest(BaseModel):
    role: RoleName


class UserResponse(BaseModel):
    id: str
    email: str | None = None
    role: str
