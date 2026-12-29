from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.analytics_notifications.course_analytics_service import (
    calculate_average_grade,
    calculate_grade_distribution,
    calculate_submission_percentage,
    get_course_analytics,
)
from app.modules.analytics_notifications.router import router as analytics_router

app = FastAPI()
app.include_router(analytics_router)
client = TestClient(app)

COURSE_1 = "10000000-0000-0000-0000-000000000001"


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
    res = client.get(f"/api/courses/{COURSE_1}/analytics?assignment_id=a1")
    assert res.status_code == 200
    body = res.json()
    assert body["selected_assignment_id"] == "a1"
    assert len(body["assignments"]) == 1

    res_missing = client.get("/api/courses/non-existent/analytics")
    assert res_missing.status_code == 404
