from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.modules.auth.security import get_current_user

from .course_analytics_schemas import CourseAnalyticsResponse
from .course_analytics_service import get_course_analytics
from .deadline_reminder_schemas import (
    DeadlineReminderNotification,
    TriggerDeadlineRemindersRequest,
    TriggerDeadlineRemindersResponse,
)
from .deadline_reminder_service import (
    get_student_deadline_reminders,
    trigger_deadline_reminders,
)
from .schemas import (
    CacheHealthStatus,
    NotificationListResponse,
    NotificationResponse,
    StudentProgressResponse,
)
from .service import (
    NotificationNotFoundError,
    StudentNotFoundError,
    analytics_notifications_cache_service,
    notification_service,
    student_progress_service,
)

router = APIRouter(tags=["Analytics & Notifications"])


@router.get("/api/analytics-notifications/health", response_model=CacheHealthStatus)
def health_check() -> CacheHealthStatus:
    health = analytics_notifications_cache_service.health_status()
    return CacheHealthStatus(
        status=health["status"],
        cache_provider=health["cache_provider"],
        cache_enabled=health["cache_enabled"],
        entry_count=health["entry_count"],
        expired_entries_removed=health["expired_entries_removed"],
        ttl_seconds=health["ttl_seconds"],
        max_entries=health["max_entries"],
    )


def _require_student_access(
    current_user: dict[str, object],
    student_id: str,
) -> None:
    user_id = current_user.get("id")
    role = current_user.get("role")
    if role == "admin":
        return
    if role == "student" and user_id == student_id:
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="You are not authorized to view this student's progress.",
    )


def _get_student_progress(student_id: str) -> StudentProgressResponse:
    try:
        return StudentProgressResponse(
            **student_progress_service.get_student_progress(student_id)
        )
    except StudentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        ) from None


@router.get(
    "/api/students/{student_id}/progress",
    response_model=StudentProgressResponse,
)
def student_progress(
    student_id: str,
    current_user: dict[str, object] = Depends(get_current_user),
) -> StudentProgressResponse:
    _require_student_access(current_user, student_id)
    return _get_student_progress(student_id)


@router.get(
    "/api/students/{student_id}/dashboard",
    response_model=StudentProgressResponse,
)
def student_dashboard(student_id: str) -> StudentProgressResponse:
    return _get_student_progress(student_id)


@router.get(
    "/api/courses/{course_id}/analytics",
    response_model=CourseAnalyticsResponse,
)
def course_analytics(
    course_id: str,
    assignment_id: Optional[str] = Query(default=None, description="Optional assignment filter"),
) -> CourseAnalyticsResponse:
    cache_key = f"course_analytics:{course_id}:{assignment_id or 'all'}"
    try:
        data = analytics_notifications_cache_service.get_dashboard_data(
            cache_key,
            lambda: get_course_analytics(course_id, assignment_id=assignment_id).model_dump(),
        )
        return CourseAnalyticsResponse(**data)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/api/notifications/deadline-reminders/trigger",
    response_model=TriggerDeadlineRemindersResponse,
)
def trigger_reminders_route(
    payload: TriggerDeadlineRemindersRequest = TriggerDeadlineRemindersRequest(),
) -> TriggerDeadlineRemindersResponse:
    return trigger_deadline_reminders(
        reference_time=payload.reference_time,
        window_hours=payload.window_hours,
    )


@router.get(
    "/api/students/{student_id}/notifications/deadline-reminders",
    response_model=list[DeadlineReminderNotification],
)
def list_student_deadline_reminders(student_id: str) -> list[DeadlineReminderNotification]:
    return get_student_deadline_reminders(student_id)


def _require_authenticated_user_id(current_user: dict[str, object]) -> str:
    user_id = current_user.get("id")
    if not isinstance(user_id, str) or not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user_id


@router.get(
    "/api/notifications",
    response_model=NotificationListResponse,
)
def list_my_notifications(
    current_user: dict[str, object] = Depends(get_current_user),
) -> NotificationListResponse:
    user_id = _require_authenticated_user_id(current_user)
    return NotificationListResponse(
        **notification_service.get_user_notifications(user_id)
    )


@router.patch(
    "/api/notifications/{notification_id}/read",
    response_model=NotificationResponse,
)
def mark_notification_as_read(
    notification_id: str,
    current_user: dict[str, object] = Depends(get_current_user),
) -> NotificationResponse:
    user_id = _require_authenticated_user_id(current_user)
    try:
        notification = notification_service.mark_as_read(
            notification_id=notification_id,
            user_id=user_id,
        )
        return NotificationResponse(**notification)
    except NotificationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        ) from None


@router.patch("/api/notifications/read-all")
def mark_all_notifications_as_read(
    current_user: dict[str, object] = Depends(get_current_user),
) -> dict[str, int]:
    user_id = _require_authenticated_user_id(current_user)
    updated_count = notification_service.mark_all_as_read(user_id)
    return {"updatedCount": updated_count}

@router.post(
    "/api/students/{student_id}/notifications/new-grade",
    response_model=NotificationResponse | None,
    status_code=status.HTTP_201_CREATED,
)
def trigger_new_grade_notification(
    student_id: str,
    assignment_title: str = Query(...),
    grade: float = Query(...),
    assignment_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    previous_grade: Optional[float] = Query(default=None),
) -> NotificationResponse | None:
    notification = notification_service.create_new_grade_notification(
        student_id=student_id,
        assignment_title=assignment_title,
        grade=grade,
        assignment_id=assignment_id,
        course_id=course_id,
        previous_grade=previous_grade,
    )
    if notification is None:
        return None
    return NotificationResponse(**notification)