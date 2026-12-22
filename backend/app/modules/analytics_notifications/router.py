from typing import Any

from fastapi import APIRouter

from .dashboard_mocks import load_student_dashboard_data
from .schemas import CacheHealthStatus
from .service import analytics_notifications_cache_service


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
