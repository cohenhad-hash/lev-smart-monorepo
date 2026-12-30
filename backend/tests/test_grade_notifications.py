import pytest

from app.modules.analytics_notifications.service import (
    NotificationNotFoundError,
    NotificationService,
)


def _build_service() -> NotificationService:
    return NotificationService()


def test_create_new_grade_notification_creates_for_correct_student():
    service = _build_service()

    result = service.create_new_grade_notification(
        student_id="student-123",
        assignment_id="assign-1",
        assignment_title="עבודה 1",
        grade=95,
        course_id="course-1",
    )

    assert result is not None
    assert result["userId"] == "student-123"
    assert result["type"] == "new_grade"
    assert result["isRead"] is False


def test_mark_notification_as_read_decrements_unread_count():
    service = _build_service()

    created = service.create_new_grade_notification(
        student_id="student-123",
        assignment_id="assign-1",
        assignment_title="עבודה 1",
        grade=95,
        course_id="course-1",
    )

    assert service.get_user_notifications("student-123")["unreadCount"] == 1

    service.mark_as_read(created["id"], user_id="student-123")

    updated = service.get_user_notifications("student-123")
    assert updated["unreadCount"] == 0
    assert updated["notifications"][0]["isRead"] is True


def test_notifications_are_scoped_to_correct_student():
    service = _build_service()
    service.create_notification(
        user_id="student-123",
        title="פורסם ציון חדש",
        message="התקבל ציון 95 במטלה 'עבודה 1'",
        notification_type="new_grade",
        related_assignment_id="assign-1",
        related_course_id="course-1",
    )

    student_result = service.get_user_notifications("student-123")
    other_result = service.get_user_notifications("other-student-999")

    assert len(student_result["notifications"]) == 1
    assert student_result["unreadCount"] == 1
    assert len(other_result["notifications"]) == 0
    assert other_result["unreadCount"] == 0


def test_mark_notification_as_read_rejects_other_student():
    service = _build_service()
    created = service.create_notification(
        user_id="student-123",
        title="פורסם ציון חדש",
        message="התקבל ציון 95 במטלה 'עבודה 1'",
        notification_type="new_grade",
    )

    with pytest.raises(NotificationNotFoundError):
        service.mark_as_read(created["id"], user_id="other-student-999")