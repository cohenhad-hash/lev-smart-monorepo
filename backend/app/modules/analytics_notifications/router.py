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
from .schemas import CacheHealthStatus, StudentProgressResponse
from .service import (
    StudentNotFoundError,
    analytics_notifications_cache_service,
    student_progress_service,
)
from .notification_job_schemas import (
    EnqueueNotificationRequest,
    EnqueueNotificationResponse,
    JobStatus,
    NotificationJob,
    QueueMetricsResponse,
)
from .notification_queue_service import notification_queue_service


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

@router.post(
    "/api/notifications/jobs",
    response_model=EnqueueNotificationResponse,
    status_code=202,
)
async def enqueue_notification_job(
    payload: EnqueueNotificationRequest,
) -> EnqueueNotificationResponse:
    notification_queue_service.start_worker()
    job, deduplicated = notification_queue_service.enqueue(
        notification_type=payload.notification_type,
        payload=payload.payload,
        idempotency_key=payload.idempotency_key,
        max_attempts=payload.max_attempts,
    )
    msg = (
        "Duplicate job ignored (idempotency key already seen)."
        if deduplicated
        else "Notification job queued for asynchronous processing."
    )
    return EnqueueNotificationResponse(
        job_id=job.job_id,
        status=job.status,
        deduplicated=deduplicated,
        message=msg,
    )


@router.get(
    "/api/notifications/jobs/metrics",
    response_model=QueueMetricsResponse,
)
def get_notification_queue_metrics() -> QueueMetricsResponse:
    return notification_queue_service.get_metrics()


@router.get(
    "/api/notifications/jobs/{job_id}",
    response_model=NotificationJob,
)
def get_notification_job_status(job_id: str) -> NotificationJob:
    job = notification_queue_service.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return job
