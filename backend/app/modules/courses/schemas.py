from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class EnrollStudentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID


class CourseSummary(BaseModel):
    id: UUID
    course_code: str
    title: str


class StudentCourse(CourseSummary):
    lecturer_name: str | None
    lecturer_email: str | None


class EnrollmentByEmail(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CourseDetails(CourseSummary):
    description: str | None
    semester: str | None
    syllabus_url: str | None


class UpdateCourseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    course_code: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    semester: str | None = Field(default=None, max_length=50)
    syllabus_url: HttpUrl | None = None


class CourseCreateRequest(BaseModel):
    course_code: str = Field(..., min_length=1, max_length=20)
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=2000)
    semester: str = Field(..., min_length=1, max_length=50)
    lecturer_id: str = Field(..., min_length=1)
    ta_ids: list[str] = Field(default_factory=list)
    syllabus_url: str | None = ""

    @field_validator("syllabus_url")
    @classmethod
    def validate_syllabus(cls, value: str | None):
        if value:
            HttpUrl(value)
        return value

    @field_validator("course_code", "title", "description", "semester", "lecturer_id", mode="before")
    @classmethod
    def not_blank(cls, v: str):
        if isinstance(v, str):
            s = v.strip()
            if s == "":
                raise ValueError("must not be blank")
            return s
        raise ValueError("must be a string")


class CourseResponse(BaseModel):
    id: str
    course_code: str
    title: str
    description: str
    semester: str
    lecturer_id: str
    ta_ids: list[str] = Field(default_factory=list)
    syllabus_url: str | None = ""
    created_at: datetime


class TopicCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(strict=True, min_length=1, max_length=120, pattern=r"^[^\p{Cc}]+$")


class CourseTopic(BaseModel):
    id: UUID
    course_id: UUID
    name: str


class MaterialSummary(BaseModel):
    id: UUID
    title: str
    original_filename: str
    folder_id: UUID | None
    mime_type: str
    size_bytes: int = Field(ge=0)
    created_at: datetime
