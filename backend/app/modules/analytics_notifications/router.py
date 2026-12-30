from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.modules.auth.security import get_current_user

from .course_analytics_schemas import CourseAnalyticsResponse
from .course_analytics_service import get_course_analytics
from .repository import (
    AnalyticsStoreError,
    AnalyticsStoreNotConfigured,
    load_course_owner_id,
)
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
    LecturerDashboardResponse,
    StudentProgressResponse,
)
from .service import (
    StudentNotFoundError,
    analytics_notifications_cache_service,
    lecturer_dashboard_service,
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


def _require_lecturer_access(
    current_user: dict[str, object],
    lecturer_id: str,
) -> None:
    user_id = current_user.get("id")
    role = current_user.get("role")
    if role == "admin":
        return
    if role == "lecturer" and user_id == lecturer_id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to view this lecturer dashboard.",
    )


def _require_course_access(
    current_user: dict[str, object],
    course_id: str,
) -> None:
    role = current_user.get("role")
    user_id = str(current_user.get("id") or "")
    if role == "admin":
        return
    if role != "lecturer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only course lecturers or admins can view course analytics.",
        )
    try:
        owner_id = load_course_owner_id(course_id)
    except (AnalyticsStoreError, AnalyticsStoreNotConfigured) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analytics data store is unavailable.",
        ) from exc
    if owner_id is None:
        raise HTTPException(status_code=404, detail="Course not found")
    if owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this course analytics.",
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
    except (AnalyticsStoreError, AnalyticsStoreNotConfigured) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analytics data store is unavailable.",
        ) from exc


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
def student_dashboard(
    student_id: str,
    current_user: dict[str, object] = Depends(get_current_user),
) -> StudentProgressResponse:
    _require_student_access(current_user, student_id)
    return _get_student_progress(student_id)


@router.get(
    "/api/courses/{course_id}/analytics",
    response_model=CourseAnalyticsResponse,
)
def course_analytics(
    course_id: str,
    assignment_id: Optional[str] = Query(default=None, description="Optional assignment filter"),
    current_user: dict[str, object] = Depends(get_current_user),
) -> CourseAnalyticsResponse:
    _require_course_access(current_user, course_id)
    cache_key = f"course_analytics:{course_id}:{assignment_id or 'all'}"
    try:
        data = analytics_notifications_cache_service.get_dashboard_data(
            cache_key,
            lambda: get_course_analytics(course_id, assignment_id=assignment_id).model_dump(),
        )
        return CourseAnalyticsResponse(**data)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (AnalyticsStoreError, AnalyticsStoreNotConfigured) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analytics data store is unavailable.",
        ) from exc


@router.get(
    "/api/lecturers/{lecturer_id}/dashboard",
    response_model=LecturerDashboardResponse,
)
def lecturer_dashboard(
    lecturer_id: str,
    current_user: dict[str, object] = Depends(get_current_user),
) -> LecturerDashboardResponse:
    _require_lecturer_access(current_user, lecturer_id)
    try:
        return LecturerDashboardResponse(
            **lecturer_dashboard_service.get_lecturer_dashboard(lecturer_id)
        )
    except StudentNotFoundError:
        raise HTTPException(status_code=404, detail="Lecturer not found.") from None
    except (AnalyticsStoreError, AnalyticsStoreNotConfigured) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analytics data store is unavailable.",
        ) from exc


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