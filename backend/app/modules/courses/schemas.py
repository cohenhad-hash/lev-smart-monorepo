from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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


class CourseDraftCreateRequest(BaseModel):
    user_id: UUID
    course_code: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str
    semester: str = Field(min_length=1)
    syllabus_url: str = ""
    lecturer_id: UUID | None = None
    ta_ids: list[UUID] = Field(default_factory=list)


class CourseViewer(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    role: Literal["student", "lecturer", "admin"]
    taught_course_ids: list[UUID] = Field(default_factory=list, alias="taughtCourseIds")


class CourseListResponse(BaseModel):
    user: CourseViewer
    courses: list[Course]
