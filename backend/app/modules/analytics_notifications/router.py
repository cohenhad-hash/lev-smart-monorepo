from fastapi import APIRouter, Depends, HTTPException, status

from app.modules.auth.security import get_current_user

from .schemas import CacheHealthStatus, StudentProgressResponse
from .service import (
    StudentNotFoundError,
    analytics_notifications_cache_service,
    student_progress_service,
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
