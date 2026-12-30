from typing import Any, Dict, List, Optional

from .course_analytics_schemas import (
    AssignmentAnalyticsDTO,
    CourseAnalyticsResponse,
    GradeDistributionBin,
)
from .repository import load_dashboard_data

# Test-only fallback dataset. Production analytics must supply repository data.
MOCK_COURSES: List[Dict[str, Any]] = [
    {
        "course_id": "10000000-0000-0000-0000-000000000001",
        "title": "מבוא להנדסת תוכנה",
        "enrolled_student_ids": ["s1", "s2", "s3", "s4", "s5"],
    },
    {
        "course_id": "10000000-0000-0000-0000-000000000002",
        "title": "בסיסי נתונים",
        "enrolled_student_ids": ["s1", "s2", "s3"],
    },
]

MOCK_ASSIGNMENTS: List[Dict[str, Any]] = [
    {
        "assignment_id": "a1",
        "course_id": "10000000-0000-0000-0000-000000000001",
        "title": "מטלה 1 - דרישות ו-UML",
    },
    {
        "assignment_id": "a2",
        "course_id": "10000000-0000-0000-0000-000000000001",
        "title": "מטלה 2 - ארכיטקטורה ובדיקות",
    },
    {
        "assignment_id": "a3",
        "course_id": "10000000-0000-0000-0000-000000000002",
        "title": "מטלה 1 - ERD ונרמול",
    },
]

MOCK_SUBMISSIONS: List[Dict[str, Any]] = [
    {"assignment_id": "a1", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s1", "grade": 92},
    {"assignment_id": "a1", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s2", "grade": 78},
    {"assignment_id": "a1", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s3", "grade": 85},
    {"assignment_id": "a1", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s4", "grade": 54},
    {"assignment_id": "a2", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s1", "grade": 95},
    {"assignment_id": "a2", "course_id": "10000000-0000-0000-0000-000000000001", "student_id": "s2", "grade": None},
    {"assignment_id": "a3", "course_id": "10000000-0000-0000-0000-000000000002", "student_id": "s1", "grade": 88},
    {"assignment_id": "a3", "course_id": "10000000-0000-0000-0000-000000000002", "student_id": "s2", "grade": 67},
]

GRADE_BINS = [
    ("0-54", 0, 54),
    ("55-69", 55, 69),
    ("70-79", 70, 79),
    ("80-89", 80, 89),
    ("90-100", 90, 100),
]


def calculate_average_grade(grades: List[float]) -> Optional[float]:
    if not grades:
        return None
    return round(sum(grades) / len(grades), 2)


def calculate_submission_percentage(submitted_count: int, total_students: int) -> float:
    if total_students <= 0:
        return 0.0
    percentage = (submitted_count / total_students) * 100
    return round(min(percentage, 100.0), 2)


def calculate_grade_distribution(grades: List[float]) -> List[GradeDistributionBin]:
    total = len(grades)
    bins: List[GradeDistributionBin] = []

    for label, min_score, max_score in GRADE_BINS:
        count = sum(1 for g in grades if min_score <= g <= max_score)
        pct = round((count / total) * 100, 2) if total > 0 else 0.0
        bins.append(
            GradeDistributionBin(
                label=label,
                min_score=min_score,
                max_score=max_score,
                count=count,
                percentage=pct,
            )
        )
    return bins


def get_course_analytics(
    course_id: str,
    assignment_id: Optional[str] = None,
    courses: Optional[List[Dict[str, Any]]] = None,
    assignments: Optional[List[Dict[str, Any]]] = None,
    submissions: Optional[List[Dict[str, Any]]] = None,
) -> CourseAnalyticsResponse:
    source = None
    if any(value is None for value in (courses, assignments, submissions)):
        source = load_dashboard_data()
        courses_data = courses if courses is not None else source["courses"]
        assignments_data = (
            assignments if assignments is not None else source["assignments"]
        )
        submissions_data = (
            submissions if submissions is not None else source["submissions"]
        )
    else:
        courses_data = courses
        assignments_data = assignments
        submissions_data = submissions

    course = next((c for c in courses_data if c["course_id"] == course_id), None)
    if course is None:
        raise ValueError(f"Course '{course_id}' not found")

    enrolled_ids = []
    if source is not None:
        enrolled_ids = [
            row.get("user_id")
            for row in source.get("course_enrollments", [])
            if row.get("course_id") == course_id
            and str(row.get("role") or "").lower() == "student"
        ]
    total_students = len(set(enrolled_ids or course.get("enrolled_student_ids", [])))
    course_assignments = [a for a in assignments_data if a["course_id"] == course_id]

    if assignment_id is not None:
        course_assignments = [a for a in course_assignments if a["assignment_id"] == assignment_id]
        if not course_assignments:
            raise ValueError(f"Assignment '{assignment_id}' not found in course '{course_id}'")

    assignment_dtos: List[AssignmentAnalyticsDTO] = []
    all_grades: List[float] = []

    for assignment in course_assignments:
        aid = assignment["assignment_id"]
        assignment_subs = [
            s for s in submissions_data
            if s["course_id"] == course_id and s["assignment_id"] == aid
        ]

        # Count unique students who submitted
        unique_submitters = {s["student_id"] for s in assignment_subs}
        submitted_count = len(unique_submitters)

        # Valid numeric grades only
        grades = [
            float(s["grade"])
            for s in assignment_subs
            if s.get("grade") is not None
        ]
        all_grades.extend(grades)

        assignment_dtos.append(
            AssignmentAnalyticsDTO(
                assignment_id=aid,
                title=assignment["title"],
                average_grade=calculate_average_grade(grades),
                graded_count=len(grades),
                submitted_count=submitted_count,
                total_students=total_students,
                submission_percentage=calculate_submission_percentage(submitted_count, total_students),
                grade_distribution=calculate_grade_distribution(grades),
            )
        )

    return CourseAnalyticsResponse(
        course_id=course_id,
        course_title=course["title"],
        selected_assignment_id=assignment_id,
        total_students=total_students,
        overall_average_grade=calculate_average_grade(all_grades),
        overall_grade_distribution=calculate_grade_distribution(all_grades),
        assignments=assignment_dtos,
    )
