from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

from .deadline_reminder_schemas import (
    DEFAULT_REMINDER_WINDOWS_HOURS,
    NOTIFICATION_TYPE_DEADLINE_REMINDER,
    DeadlineReminderNotification,
    TriggerDeadlineRemindersResponse,
)

# In-memory mock data & reminder history (replace with DB repository when ready)
MOCK_REMINDER_COURSES: List[Dict[str, Any]] = [
    {
        "course_id": "10000000-0000-0000-0000-000000000001",
        "title": "מבוא להנדסת תוכנה",
        "enrolled_student_ids": ["s1", "s2", "s3"],
    },
    {
        "course_id": "10000000-0000-0000-0000-000000000002",
        "title": "בסיסי נתונים",
        "enrolled_student_ids": ["s1", "s2"],
    },
]

MOCK_REMINDER_ASSIGNMENTS: List[Dict[str, Any]] = [
    {
        "assignment_id": "a10",
        "course_id": "10000000-0000-0000-0000-000000000002",
        "title": "מטלה 2 - שאילתות SQL",
        "due_date": "2026-12-29T18:00:00Z",
    },
    {
        "assignment_id": "a11",
        "course_id": "10000000-0000-0000-0000-000000000001",
        "title": "מטלה 3 - דיאגרמות רצף",
        "due_date": "2026-12-30T10:00:00Z",
    },
]

MOCK_REMINDER_SUBMISSIONS: List[Dict[str, Any]] = [
    {"assignment_id": "a10", "student_id": "s1"},  # s1 already submitted a10
]

# Stores (student_id, assignment_id, window_hours, due_date_iso) -> notification
_SENT_REMINDER_KEYS: Set[Tuple[str, str, int, str]] = set()
_REMINDER_NOTIFICATIONS: List[DeadlineReminderNotification] = []


def _parse_utc(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def clear_reminder_state() -> None:
    """Helper for unit tests to reset in-memory reminder history."""
    _SENT_REMINDER_KEYS.clear()
    _REMINDER_NOTIFICATIONS.clear()


def build_reminder_message(course_title: str, assignment_title: str, window_hours: int) -> Tuple[str, str]:
    title = f"תזכורת הגשה: {assignment_title}"
    message = (
        f"נותרו פחות מ-{window_hours} שעות להגשת המטלה \"{assignment_title}\" "
        f"בקורס {course_title}."
    )
    return title, message


def match_reminder_window(
    now: datetime,
    due_date: datetime,
    windows_hours: List[int],
) -> Optional[int]:
    """Return the tightest matching window (in hours) if assignment is upcoming and due soon."""
    remaining_seconds = (due_date - now).total_seconds()
    if remaining_seconds <= 0:
        return None  # Past due

    remaining_hours = remaining_seconds / 3600.0
    sorted_windows = sorted(windows_hours)
    for window in sorted_windows:
        if remaining_hours <= window:
            return window
    return None


def find_unsubmitted_students(
    course: Dict[str, Any],
    assignment_id: str,
    submissions: List[Dict[str, Any]],
) -> List[str]:
    submitted_ids = {
        s["student_id"] for s in submissions if s["assignment_id"] == assignment_id
    }
    return [
        student_id
        for student_id in course.get("enrolled_student_ids", [])
        if student_id not in submitted_ids
    ]


def trigger_deadline_reminders(
    reference_time: Optional[datetime] = None,
    window_hours: Optional[List[int]] = None,
    courses: Optional[List[Dict[str, Any]]] = None,
    assignments: Optional[List[Dict[str, Any]]] = None,
    submissions: Optional[List[Dict[str, Any]]] = None,
) -> TriggerDeadlineRemindersResponse:
    now = _parse_utc(reference_time) if reference_time else datetime.now(timezone.utc)
    windows = window_hours if window_hours is not None else DEFAULT_REMINDER_WINDOWS_HOURS
    courses_data = courses if courses is not None else MOCK_REMINDER_COURSES
    assignments_data = assignments if assignments is not None else MOCK_REMINDER_ASSIGNMENTS
    submissions_data = submissions if submissions is not None else MOCK_REMINDER_SUBMISSIONS

    courses_by_id = {c["course_id"]: c for c in courses_data}
    created: List[DeadlineReminderNotification] = []
    skipped_duplicates = 0

    for assignment in assignments_data:
        course = courses_by_id.get(assignment["course_id"])
        if not course:
            continue

        due_dt = _parse_utc(assignment["due_date"])
        matched_window = match_reminder_window(now, due_dt, windows)
        if matched_window is None:
            continue

        unsubmitted = find_unsubmitted_students(course, assignment["assignment_id"], submissions_data)
        due_key = due_dt.isoformat()

        for student_id in unsubmitted:
            dedup_key = (student_id, assignment["assignment_id"], matched_window, due_key)
            if dedup_key in _SENT_REMINDER_KEYS:
                skipped_duplicates += 1
                continue

            title, message = build_reminder_message(
                course["title"], assignment["title"], matched_window
            )
            notification = DeadlineReminderNotification(
                notification_id=str(uuid4()),
                user_id=student_id,
                type=NOTIFICATION_TYPE_DEADLINE_REMINDER,
                title=title,
                message=message,
                is_read=False,
                related_entity_id=assignment["assignment_id"],
                course_id=course["course_id"],
                window_hours=matched_window,
                due_date=due_dt,
                created_at=now,
            )
            _SENT_REMINDER_KEYS.add(dedup_key)
            _REMINDER_NOTIFICATIONS.append(notification)
            created.append(notification)

    return TriggerDeadlineRemindersResponse(
        checked_assignments=len(assignments_data),
        reminders_created=len(created),
        reminders_skipped_duplicate=skipped_duplicates,
        created_notifications=created,
    )


def get_student_deadline_reminders(student_id: str) -> List[DeadlineReminderNotification]:
    return [n for n in _REMINDER_NOTIFICATIONS if n.user_id == student_id]
