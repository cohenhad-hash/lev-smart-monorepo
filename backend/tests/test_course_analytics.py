from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import patch

from app.modules.analytics_notifications.course_analytics_service import (
    calculate_average_grade,
    calculate_grade_distribution,
    calculate_submission_percentage,
    get_course_analytics,
)
from app.modules.analytics_notifications.router import router as analytics_router
from app.modules.auth.security import get_current_user
import app.modules.analytics_notifications.course_analytics_service as course_analytics_module
import app.modules.analytics_notifications.router as analytics_router_module

app = FastAPI()
app.include_router(analytics_router)
client = TestClient(app)

COURSE_1 = "10000000-0000-0000-0000-000000000001"
LECTURER_ID = "00000000-0000-0000-0000-000000000010"

SOURCE = {
    "users": [],
    "courses": [
        {
            "course_id": COURSE_1,
            "title": "מבוא להנדסת תוכנה",
            "lecturer_id": LECTURER_ID,
        }
    ],
    "course_enrollments": [
        {"course_id": COURSE_1, "user_id": f"s{index}", "role": "student"}
        for index in range(1, 6)
    ],
    "assignments": [
        {
            "assignment_id": "a1",
            "course_id": COURSE_1,
            "title": "מטלה 1 - דרישות ו-UML",
        },
        {
            "assignment_id": "a2",
            "course_id": COURSE_1,
            "title": "מטלה 2 - ארכיטקטורה ובדיקות",
        },
    ],
    "submissions": [
        {"assignment_id": "a1", "course_id": COURSE_1, "student_id": "s1", "grade": 92},
        {"assignment_id": "a1", "course_id": COURSE_1, "student_id": "s2", "grade": 78},
        {"assignment_id": "a1", "course_id": COURSE_1, "student_id": "s3", "grade": 85},
        {"assignment_id": "a1", "course_id": COURSE_1, "student_id": "s4", "grade": 54},
        {"assignment_id": "a2", "course_id": COURSE_1, "student_id": "s1", "grade": 95},
        {"assignment_id": "a2", "course_id": COURSE_1, "student_id": "s2", "grade": None},
    ],
}


def setup_function():
    app.dependency_overrides[get_current_user] = lambda: {
        "id": LECTURER_ID,
        "role": "lecturer",
    }


def teardown_function():
    app.dependency_overrides.clear()


def test_calculate_average_grade():
    assert calculate_average_grade([80, 90, 100]) == 90.0
    assert calculate_average_grade([]) is None


def test_calculate_submission_percentage():
    assert calculate_submission_percentage(4, 5) == 80.0
    assert calculate_submission_percentage(0, 0) == 0.0
    assert calculate_submission_percentage(6, 5) == 100.0


def test_calculate_grade_distribution():
    bins = calculate_grade_distribution([50, 60, 75, 85, 95])
    counts = {b.label: b.count for b in bins}
    assert counts == {
        "0-54": 1,
        "55-69": 1,
        "70-79": 1,
        "80-89": 1,
        "90-100": 1,
    }


def test_course_analytics_full_course():
    with patch.object(
        course_analytics_module,
        "load_dashboard_data",
        return_value=SOURCE,
    ):
        result = get_course_analytics(COURSE_1)
    assert result.course_id == COURSE_1
    assert result.total_students == 5
    assert len(result.assignments) == 2

    a1 = next(a for a in result.assignments if a.assignment_id == "a1")
    assert a1.submitted_count == 4
    assert a1.submission_percentage == 80.0
    assert a1.graded_count == 4
    assert a1.average_grade == 77.25


def test_course_analytics_endpoint_filter_and_404():
    with patch.object(
        analytics_router_module,
        "load_course_owner_id",
        return_value=LECTURER_ID,
    ), patch.object(
        course_analytics_module,
        "load_dashboard_data",
        return_value=SOURCE,
    ):
        res = client.get(f"/api/courses/{COURSE_1}/analytics?assignment_id=a1")
        res_missing = client.get("/api/courses/non-existent/analytics")

    assert res.status_code == 200
    body = res.json()
    assert body["selected_assignment_id"] == "a1"
    assert len(body["assignments"]) == 1

    assert res_missing.status_code == 404
