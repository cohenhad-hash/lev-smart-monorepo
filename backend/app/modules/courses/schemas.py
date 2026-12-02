from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class EnrollStudentRequest(BaseModel):
    user_id: UUID


class CourseSummary(BaseModel):
    id: UUID
    course_code: str
    title: str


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