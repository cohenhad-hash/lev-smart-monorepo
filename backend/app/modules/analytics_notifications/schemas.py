from typing import Literal

from pydantic import BaseModel, Field


class CacheHealthStatus(BaseModel):
    status: str
    cache_provider: str
    cache_enabled: bool
    entry_count: int
    expired_entries_removed: int
    ttl_seconds: int
    max_entries: int


class CacheItem(BaseModel):
    key: str
    value: object


class StudentSummary(BaseModel):
    id: str
    fullName: str
    email: str
    role: str
    enrolledCourseIds: list[str] = Field(default_factory=list)


class AssignmentProgress(BaseModel):
    submitted: int
    total: int
    percentage: int
    submittedCount: int
    pendingCount: int
    progressPercentage: int = Field(ge=0, le=100)


class CourseProgress(BaseModel):
    courseId: str
    courseName: str
    courseCode: str = ""
    submittedCount: int
    pendingCount: int
    progressPercentage: int = Field(ge=0, le=100)


class UpcomingAssignment(BaseModel):
    id: str
    title: str
    courseName: str
    dueDate: str
    status: str
    statusCode: Literal["open", "overdue"]


class AssignmentStatus(BaseModel):
    assignmentId: str
    courseId: str
    status: Literal["submitted", "open", "overdue"]


class StudentProgressResponse(BaseModel):
    student: StudentSummary
    averageGrade: float | None
    assignmentsProgress: AssignmentProgress
    courseProgress: list[CourseProgress]
    assignmentStatuses: list[AssignmentStatus]
    upcomingAssignments: list[UpcomingAssignment]


class LecturerCourseSummary(BaseModel):
    id: str
    code: str
    title: str
    semester: str
    studentsCount: int
    averageGrade: float | None
    submissionRate: float


class LecturerDashboardResponse(BaseModel):
    lecturerId: str
    lecturerName: str
    courses: list[LecturerCourseSummary]
