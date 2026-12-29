from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, HttpUrl, field_validator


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


class EnrollStudentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID


class CourseSummary(BaseModel):
    id: UUID = Field(validation_alias=AliasChoices("course_id", "id"))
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
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    course_code: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    semester: str = Field(min_length=1, max_length=50)
    lecturer_id: str = Field(min_length=1)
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
    def not_blank(cls, value: str):
        if isinstance(value, str):
            stripped = value.strip()
            if stripped:
                return stripped
        raise ValueError("must be a non-empty string")


class CourseResponse(BaseModel):
    id: str
    course_id: str | None = None
    course_code: str
    title: str
    description: str
    semester: str
    lecturer_id: str
    ta_ids: list[str] = Field(default_factory=list)
    syllabus_url: str | None = ""
    created_at: datetime
    status: Literal["draft", "published"] = "draft"


class CourseStatusUpdateRequest(BaseModel):
    user_id: UUID
    status: Literal["draft", "published"]


class CourseDraftCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_id: UUID
    course_code: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    semester: str = Field(min_length=1, max_length=50)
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


class CourseMaterialResponse(BaseModel):
    id: UUID
    course_id: UUID
    folder_id: UUID | None
    title: str
    original_filename: str
    storage_path: str
    mime_type: str
    size_bytes: int
    uploaded_by: UUID
    created_at: datetime
    updated_at: datetime


class TopicCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(strict=True, min_length=1, max_length=120, pattern=r"^[^\p{Cc}]+$")


class CourseTopic(BaseModel):
    id: UUID
    course_id: UUID
    name: str


class CourseMaterial(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    description: str | None = None
    topic_id: UUID | None = None
    file_url: str | None = None


class AssignmentResponse(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    description: str | None = None
    due_date: datetime
    attachment_path: str | None = None
    attachment_url: str | None = None
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class MaterialSummary(BaseModel):
    id: UUID
    title: str
    original_filename: str
    folder_id: UUID | None
    mime_type: str
    size_bytes: int = Field(ge=0)
    created_at: datetime
