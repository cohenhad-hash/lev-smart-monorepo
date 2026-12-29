from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from .course_analytics_schemas import CourseAnalyticsResponse
from .course_analytics_service import get_course_analytics
from .dashboard_mocks import load_student_dashboard_data
from .schemas import CacheHealthStatus
from .service import analytics_notifications_cache_service
from .deadline_reminder_schemas import (
    DeadlineReminderNotification,
    TriggerDeadlineRemindersRequest,
    TriggerDeadlineRemindersResponse,
)
from .deadline_reminder_service import (
    get_student_deadline_reminders,
    trigger_deadline_reminders,
)



router = APIRouter(tags=["Analytics & Notifications"])


@router.get("/api/analytics-notifications/health", response_model=CacheHealthStatus)
def health_check() -> CacheHealthStatus:
    status = analytics_notifications_cache_service.health_status()
    return CacheHealthStatus(
        status=status["status"],
        cache_provider=status["cache_provider"],
        cache_enabled=status["cache_enabled"],
        entry_count=status["entry_count"],
        expired_entries_removed=status["expired_entries_removed"],
        ttl_seconds=status["ttl_seconds"],
        max_entries=status["max_entries"],
    )


@router.get("/api/students/{student_id}/dashboard")
def student_dashboard(student_id: str) -> dict[str, Any]:
    return analytics_notifications_cache_service.get_dashboard_data(
        f"student_dashboard:{student_id}",
        lambda: load_student_dashboard_data(student_id),
    )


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
