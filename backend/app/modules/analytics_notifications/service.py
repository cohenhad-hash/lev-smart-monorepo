import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from .cache import analytics_cache
from .repository import load_dashboard_data


logger = logging.getLogger(__name__)

UNPUBLISHED_ASSIGNMENT_STATUSES = {
    "cancelled",
    "canceled",
    "draft",
    "unpublished",
    "not_published",
}


class StudentNotFoundError(Exception):
    pass


class AnalyticsDataError(Exception):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def student_progress_cache_key(student_id: str) -> str:
    return f"student_dashboard:{student_id}"


def lecturer_dashboard_cache_key(lecturer_id: str) -> str:
    return f"lecturer_dashboard:{lecturer_id}"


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

    def invalidate_student_progress(self, student_id: str) -> None:
        """Invalidate one student's cached progress payload."""
        self.delete(student_progress_cache_key(student_id))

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


def _is_submitted(submission: Dict[str, Any]) -> bool:
    if submission.get("status") == "submitted":
        return True
    return bool(submission.get("submitted_at"))


def _build_lecturer_dashboard(
    lecturer_id: str,
) -> Dict[str, Any]:
    data = load_dashboard_data()
    lecturer = next(
        (
            user
            for user in data["users"]
            if str(user.get("id") or "") == lecturer_id
            and str(user.get("role") or "").lower() in {"lecturer", "admin"}
        ),
        None,
    )
    if lecturer is None:
        raise StudentNotFoundError

    enrollments = data.get("course_enrollments", [])
    assignments = data.get("assignments", [])
    submissions = data.get("submissions", [])
    courses = []
    for course in data.get("courses", []):
        if str(course.get("lecturer_id") or "") != lecturer_id:
            continue
        course_id = str(course.get("course_id") or "")
        student_ids = {
            str(row.get("user_id") or "")
            for row in enrollments
            if str(row.get("course_id") or "") == course_id
            and str(row.get("role") or "").lower() == "student"
        }
        course_assignment_ids = {
            str(row.get("assignment_id") or "")
            for row in assignments
            if str(row.get("course_id") or "") == course_id
        }
        course_submissions = [
            row
            for row in submissions
            if str(row.get("course_id") or "") == course_id
            and str(row.get("assignment_id") or "") in course_assignment_ids
        ]
        submitted_ids = {
            str(row.get("student_id") or "")
            for row in course_submissions
            if _is_submitted(row)
        }
        grades = [
            float(row["grade"])
            for row in course_submissions
            if row.get("grade") is not None
        ]
        students_count = len(student_ids)
        courses.append(
            {
                "id": course_id,
                "code": str(course.get("course_code") or ""),
                "title": str(course.get("title") or ""),
                "semester": str(course.get("semester") or ""),
                "studentsCount": students_count,
                "averageGrade": (
                    round(sum(grades) / len(grades), 2) if grades else None
                ),
                "submissionRate": (
                    round(len(submitted_ids) / students_count * 100, 2)
                    if students_count
                    else 0.0
                ),
            }
        )

    return {
        "lecturerId": lecturer_id,
        "lecturerName": str(lecturer.get("fullName") or ""),
        "courses": courses,
    }


class LecturerDashboardService:
    def get_lecturer_dashboard(self, lecturer_id: str) -> Dict[str, Any]:
        return analytics_notifications_cache_service.get_dashboard_data(
            lecturer_dashboard_cache_key(lecturer_id),
            lambda: _build_lecturer_dashboard(lecturer_id),
        )


lecturer_dashboard_service = LecturerDashboardService()


class StudentProgressService:
    """Builds the shared progress payload used by dashboard and grade views."""

    def get_student_progress(self, student_id: str) -> Dict[str, Any]:
        return analytics_notifications_cache_service.get_dashboard_data(
            student_progress_cache_key(student_id),
            lambda: self._load_student_progress(student_id),
        )

    def invalidate_after_submission(self, student_id: str) -> None:
        """Call after a submission write to refresh the student's progress."""
        analytics_notifications_cache_service.invalidate_student_progress(student_id)

    def invalidate_after_grade_update(self, student_id: str) -> None:
        """Call after a grade write to refresh the student's progress."""
        analytics_notifications_cache_service.invalidate_student_progress(student_id)

    @staticmethod
    def _calculate_progress_percentage(
        submitted_count: int,
        total_count: int,
    ) -> int:
        if total_count <= 0:
            return 0
        percentage = round(submitted_count / total_count * 100)
        return max(0, min(100, percentage))

    @staticmethod
    def _parse_datetime(value: Any) -> Optional[datetime]:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str) and value.strip():
            try:
                parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            except ValueError:
                return None
        else:
            return None

        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @classmethod
    def _is_submitted(cls, submission: Optional[Dict[str, Any]]) -> bool:
        if submission is None:
            return False
        if submission.get("status") == "submitted":
            return True
        return cls._parse_datetime(submission.get("submitted_at")) is not None

    @classmethod
    def _classify_assignment_status(
        cls,
        assignment: Dict[str, Any],
        submission: Optional[Dict[str, Any]],
        now: datetime,
    ) -> str:
        if cls._is_submitted(submission):
            return "submitted"

        deadline = cls._parse_datetime(assignment.get("due_date"))
        if deadline is None:
            return "open"

        normalized_now = cls._parse_datetime(now)
        if normalized_now is None:
            return "open"
        return "overdue" if normalized_now >= deadline else "open"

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
        submissions_by_assignment: Dict[str, list[Dict[str, Any]]] = {}
        for submission in student_submissions:
            submissions_by_assignment.setdefault(
                submission["assignment_id"],
                [],
            ).append(submission)
        submitted_submissions_by_assignment = {
            assignment_id: next(
                submission
                for submission in submissions
                if self._is_submitted(submission)
            )
            for assignment_id, submissions in submissions_by_assignment.items()
            if any(self._is_submitted(submission) for submission in submissions)
        }
        submitted_assignment_ids = set(submitted_submissions_by_assignment)
        assignments = [
            assignment
            for assignment in data["assignments"]
            if str(assignment.get("status", "published")).strip().lower()
            not in UNPUBLISHED_ASSIGNMENT_STATUSES
        ]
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
        pending_count = len(assignments) - submitted_count
        progress_percentage = self._calculate_progress_percentage(
            submitted_count,
            len(assignments),
        )
        course_progress = []
        for course in data["courses"]:
            course_assignments = [
                assignment
                for assignment in assignments
                if assignment["course_id"] == course["course_id"]
            ]
            course_submitted_count = sum(
                assignment["assignment_id"] in submitted_assignment_ids
                for assignment in course_assignments
            )
            course_progress_percentage = self._calculate_progress_percentage(
                course_submitted_count,
                len(course_assignments),
            )
            course_progress.append(
                {
                    "courseId": course["course_id"],
                    "courseName": course["title"],
                    "submittedCount": course_submitted_count,
                    "pendingCount": len(course_assignments)
                    - course_submitted_count,
                    "progressPercentage": course_progress_percentage,
                }
            )

        now = _utc_now()
        assignment_statuses = [
            {
                "assignmentId": assignment["assignment_id"],
                "courseId": assignment["course_id"],
                "status": self._classify_assignment_status(
                    assignment,
                    submitted_submissions_by_assignment.get(
                        assignment["assignment_id"]
                    ),
                    now,
                ),
            }
            for assignment in assignments
        ]

        return {
            "student": student,
            "averageGrade": sum(grades) / len(grades) if grades else None,
            "assignmentsProgress": {
                "submitted": submitted_count,
                "total": len(assignments),
                "percentage": progress_percentage,
                "submittedCount": submitted_count,
                "pendingCount": pending_count,
                "progressPercentage": progress_percentage,
            },
            "courseProgress": course_progress,
            "assignmentStatuses": assignment_statuses,
            "upcomingAssignments": [
                {
                    "id": assignment["assignment_id"],
                    "title": assignment["title"],
                    "courseName": courses_by_id.get(
                        assignment["course_id"], {}
                    ).get("title", ""),
                    "dueDate": assignment["due_date"],
                    "status": "באיחור"
                    if self._classify_assignment_status(
                        assignment,
                        submitted_submissions_by_assignment.get(
                            assignment["assignment_id"]
                        ),
                        now,
                    )
                    == "overdue"
                    else "לא התחיל",
                    "statusCode": self._classify_assignment_status(
                        assignment,
                        submitted_submissions_by_assignment.get(
                            assignment["assignment_id"]
                        ),
                        now,
                    ),
                }
                for assignment in assignments
                if assignment["assignment_id"] not in submitted_assignment_ids
            ],
        }


student_progress_service = StudentProgressService()
