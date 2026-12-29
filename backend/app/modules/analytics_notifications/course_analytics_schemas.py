from typing import List, Optional
from pydantic import BaseModel, Field


class GradeDistributionBin(BaseModel):
    label: str
    min_score: int
    max_score: int
    count: int
    percentage: float


class AssignmentAnalyticsDTO(BaseModel):
    assignment_id: str
    title: str
    average_grade: Optional[float] = None
    graded_count: int = 0
    submitted_count: int = 0
    total_students: int = 0
    submission_percentage: float = 0.0
    grade_distribution: List[GradeDistributionBin] = Field(default_factory=list)


class CourseAnalyticsResponse(BaseModel):
    course_id: str
    course_title: str
    selected_assignment_id: Optional[str] = None
    total_students: int = 0
    overall_average_grade: Optional[float] = None
    overall_grade_distribution: List[GradeDistributionBin] = Field(default_factory=list)
    assignments: List[AssignmentAnalyticsDTO] = Field(default_factory=list)
