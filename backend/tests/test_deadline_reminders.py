from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.analytics_notifications.deadline_reminder_service import (
    clear_reminder_state,
    trigger_deadline_reminders,
)
from app.modules.analytics_notifications.router import router as analytics_router

app = FastAPI()
app.include_router(analytics_router)
client = TestClient(app)


def setup_function():
    clear_reminder_state()


def test_skips_submitted_and_past_due_assignments():
    courses = [{"course_id": "c1", "title": "בסיסי נתונים", "enrolled_student_ids": ["s1", "s2"]}]
    assignments = [
        {"assignment_id": "upcoming", "course_id": "c1", "title": "מטלה 1", "due_date": "2026-12-29T12:00:00Z"},
        {"assignment_id": "past", "course_id": "c1", "title": "מטלה ישנה", "due_date": "2026-12-20T12:00:00Z"},
    ]
    submissions = [{"assignment_id": "upcoming", "student_id": "s1"}]
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)  # 18h left -> 24h window

    res = trigger_deadline_reminders(
        reference_time=now,
        courses=courses,
        assignments=assignments,
        submissions=submissions,
    )
    assert res.reminders_created == 1
    assert res.created_notifications[0].user_id == "s2"
    assert res.created_notifications[0].related_entity_id == "upcoming"
    assert res.created_notifications[0].window_hours == 24


def test_prevents_duplicates_and_allows_rescheduled_due_date():
    courses = [{"course_id": "c1", "title": "הנדסת תוכנה", "enrolled_student_ids": ["s1"]}]
    assignments = [
        {"assignment_id": "a1", "course_id": "c1", "title": "מטלה 1", "due_date": "2026-12-29T12:00:00Z"},
    ]
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)

    first = trigger_deadline_reminders(reference_time=now, courses=courses, assignments=assignments, submissions=[])
    second = trigger_deadline_reminders(reference_time=now, courses=courses, assignments=assignments, submissions=[])
    assert first.reminders_created == 1
    assert second.reminders_created == 0
    assert second.reminders_skipped_duplicate == 1

    # Lecturer pushes back due date -> fresh reminder allowed
    assignments[0]["due_date"] = "2026-12-29T20:00:00Z"
    third = trigger_deadline_reminders(reference_time=now, courses=courses, assignments=assignments, submissions=[])
    assert third.reminders_created == 1


def test_trigger_and_list_endpoints():
    res = client.post(
        "/api/notifications/deadline-reminders/trigger",
        json={"reference_time": "2026-12-28T18:00:00Z"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["reminders_created"] > 0

    student_res = client.get("/api/students/s2/notifications/deadline-reminders")
    assert student_res.status_code == 200
    items = student_res.json()
    assert len(items) > 0
    assert all(item["type"] == "deadline_reminder" for item in items)
