import logging
import os
from functools import lru_cache
from typing import Any

import httpx
from postgrest.exceptions import APIError
from supabase import Client, SupabaseException, create_client

logger = logging.getLogger(__name__)


class AnalyticsStoreNotConfigured(RuntimeError):
    pass


class AnalyticsStoreError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _get_supabase_client() -> Client:
    supabase_url = os.getenv("SUPABASE_URL")
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_role_key:
        raise AnalyticsStoreNotConfigured(
            "Supabase analytics storage is not configured; "
            "set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY"
        )
    try:
        return create_client(supabase_url, service_role_key)
    except (SupabaseException, ValueError) as error:
        raise AnalyticsStoreNotConfigured(
            "Supabase analytics configuration is invalid"
        ) from error


def _load_table(table_name: str) -> list[dict[str, Any]]:
    try:
        response = _get_supabase_client().table(table_name).select("*").execute()
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        logger.exception("Could not load analytics data from %s", table_name)
        raise AnalyticsStoreError(
            f"Supabase could not read analytics data from {table_name}"
        ) from error

    rows = response.data
    if not isinstance(rows, list):
        raise AnalyticsStoreError(
            f"Supabase returned an invalid analytics result from {table_name}"
        )
    return [row for row in rows if isinstance(row, dict)]


def load_dashboard_data() -> dict[str, list[dict[str, Any]]]:
    users = _load_table("users")
    courses = _load_table("courses")
    course_enrollments = _load_table("course_enrollments")
    assignments = _load_table("assignments")
    submissions = _load_table("submissions")

    enrolled_by_student: dict[str, list[str]] = {}
    for enrollment in course_enrollments:
        student_id = str(enrollment.get("user_id") or "")
        course_id = str(enrollment.get("course_id") or "")
        if (
            student_id
            and course_id
            and str(enrollment.get("role") or "").lower() == "student"
        ):
            enrolled_by_student.setdefault(student_id, []).append(course_id)

    normalized_users = []
    for user in users:
        normalized = dict(user)
        normalized["id"] = str(normalized.get("id") or "")
        normalized["role"] = str(normalized.get("role") or "user")
        normalized["enrolledCourseIds"] = sorted(
            set(
                normalized.get("enrolledCourseIds")
                or enrolled_by_student.get(normalized["id"], [])
            )
        )
        normalized_users.append(normalized)

    normalized_courses = []
    for course in courses:
        normalized = dict(course)
        normalized["course_id"] = str(
            normalized.get("course_id") or normalized.get("id") or ""
        )
        normalized_courses.append(normalized)

    normalized_assignments = []
    for assignment in assignments:
        normalized = dict(assignment)
        normalized["assignment_id"] = str(
            normalized.get("assignment_id") or normalized.get("id") or ""
        )
        normalized["course_id"] = str(normalized.get("course_id") or "")
        normalized_assignments.append(normalized)

    normalized_submissions = []
    for submission in submissions:
        normalized = dict(submission)
        normalized["submission_id"] = str(
            normalized.get("submission_id") or normalized.get("id") or ""
        )
        normalized["assignment_id"] = str(
            normalized.get("assignment_id") or normalized.get("task_id") or ""
        )
        normalized["course_id"] = str(normalized.get("course_id") or "")
        normalized["student_id"] = str(
            normalized.get("student_id") or normalized.get("user_id") or ""
        )
        normalized_submissions.append(normalized)

    return {
        "users": normalized_users,
        "courses": normalized_courses,
        "course_enrollments": course_enrollments,
        "assignments": normalized_assignments,
        "submissions": normalized_submissions,
    }


def load_course_owner_id(course_id: str) -> str | None:
    try:
        response = (
            _get_supabase_client()
            .table("courses")
            .select("course_id, lecturer_id")
            .eq("course_id", course_id)
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        logger.exception("Could not load course ownership for %s", course_id)
        raise AnalyticsStoreError(
            "Supabase could not read course ownership"
        ) from error
    rows = response.data
    if not isinstance(rows, list):
        raise AnalyticsStoreError("Supabase returned an invalid course result")
    if not rows:
        return None
    owner_id = rows[0].get("lecturer_id")
    return str(owner_id) if owner_id is not None else None
