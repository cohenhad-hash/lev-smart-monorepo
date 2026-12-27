import logging
from typing import Any, Callable, Dict, Optional

from .cache import analytics_cache
from .dashboard_mocks import load_dashboard_data


logger = logging.getLogger(__name__)


class StudentNotFoundError(Exception):
    pass


class AnalyticsNotificationsCacheService:
    """Basic cache operations for analytics and notification data."""

    def get(self, key: str) -> Optional[Any]:
        return analytics_cache.get(key)

    def exists(self, key: str) -> bool:
        return analytics_cache.exists(key)

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        analytics_cache.set(key, value, ttl_seconds=ttl_seconds)

    def set_default_ttl(self, ttl_seconds: int) -> None:
        analytics_cache.set_default_ttl(ttl_seconds)

    def delete(self, key: str) -> None:
        analytics_cache.delete(key)

    def invalidate_dashboard_data(self, key: str) -> None:
        """Invalidate one dashboard cache entry after its source data changes."""
        self.delete(key)

    def clear(self) -> None:
        analytics_cache.clear()

    def get_or_set(self, key: str, factory: Callable[[], Any]) -> Any:
        return self.get_dashboard_data(key, factory)

    def get_dashboard_data(
        self,
        key: str,
        loader: Callable[[], Any],
        ttl_seconds: Optional[int] = None,
    ) -> Any:
        try:
            cached_data = self.get(key)
        except Exception:
            logger.warning(
                "Dashboard cache read failed; falling back to the data loader.",
                exc_info=True,
            )
        else:
            if cached_data is not None:
                return cached_data

        data = loader()
        try:
            self.set(key, data, ttl_seconds=ttl_seconds)
        except Exception:
            logger.warning(
                "Dashboard cache write failed; returning freshly loaded data.",
                exc_info=True,
            )
        return data

    def health_status(self) -> Dict[str, Any]:
        return analytics_cache.status()


analytics_notifications_cache_service = AnalyticsNotificationsCacheService()


class StudentProgressService:
    """Builds the shared progress payload used by dashboard and grade views."""

    def get_student_progress(self, student_id: str) -> Dict[str, Any]:
        cache_key = f"student_dashboard:{student_id}"
        return analytics_notifications_cache_service.get_dashboard_data(
            cache_key,
            lambda: self._load_student_progress(student_id),
        )

    def _load_student_progress(self, student_id: str) -> Dict[str, Any]:
        data = load_dashboard_data()
        student = next(
            (
                user
                for user in data["users"]
                if user["id"] == student_id and user["role"] == "student"
            ),
            None,
        )
        if student is None:
            raise StudentNotFoundError

        student_submissions = [
            submission
            for submission in data["submissions"]
            if submission["student_id"] == student_id
        ]
        submitted_assignment_ids = {
            submission["assignment_id"]
            for submission in student_submissions
            if submission["status"] == "submitted"
        }
        assignments = data["assignments"]
        courses_by_id = {
            course["course_id"]: course for course in data["courses"]
        }
        grades = [
            submission["grade"]
            for submission in student_submissions
            if submission["grade"] is not None
        ]
        submitted_count = sum(
            assignment["assignment_id"] in submitted_assignment_ids
            for assignment in assignments
        )

        return {
            "student": student,
            "averageGrade": sum(grades) / len(grades) if grades else None,
            "assignmentsProgress": {
                "submitted": submitted_count,
                "total": len(assignments),
                "percentage": round(submitted_count / len(assignments) * 100)
                if assignments
                else 0,
            },
            "upcomingAssignments": [
                {
                    "id": assignment["assignment_id"],
                    "title": assignment["title"],
                    "courseName": courses_by_id.get(
                        assignment["course_id"], {}
                    ).get("title", ""),
                    "dueDate": assignment["due_date"],
                    "status": "לא התחיל",
                }
                for assignment in assignments
                if assignment["assignment_id"] not in submitted_assignment_ids
            ],
        }


student_progress_service = StudentProgressService()
