from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class Course(BaseModel):
    course_id: UUID
    course_code: str
    title: str
    description: str
    semester: str
    lecturer_id: UUID
    ta_ids: list[UUID]
    syllabus_url: str
    created_at: datetime
    status: Literal["draft", "published"] = "draft"


class CourseStatusUpdateRequest(BaseModel):
    user_id: UUID
    status: Literal["draft", "published"]
