import os
from functools import lru_cache
from typing import Any
from uuid import UUID

import httpx
from postgrest.exceptions import APIError
from pydantic import ValidationError
from supabase import Client, SupabaseException, create_client

from .schemas import Course


class CourseStoreNotConfigured(RuntimeError):
    pass


class CourseStoreError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _get_supabase_client() -> Client:
    supabase_url = os.getenv("SUPABASE_URL")
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_role_key:
        raise CourseStoreNotConfigured(
            "Supabase storage is not configured; set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY"
        )

    try:
        return create_client(supabase_url, service_role_key)
    except (SupabaseException, ValueError) as error:
        raise CourseStoreNotConfigured("Supabase configuration is invalid") from error


def _parse_course(data: Any) -> Course:
    if not isinstance(data, dict):
        raise CourseStoreError("Supabase returned an invalid course record")
    try:
        return Course.model_validate(data)
    except ValidationError as error:
        raise CourseStoreError("Stored course does not match the Course data schema") from error


def load_course(course_id: UUID) -> Course:
    try:
        response = (
            _get_supabase_client()
            .table("courses")
            .select("*")
            .eq("course_id", str(course_id))
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        raise CourseStoreError("Supabase could not read the course") from error

    rows = response.data
    if not isinstance(rows, list):
        raise CourseStoreError("Supabase returned an invalid course query result")
    if not rows:
        raise LookupError("Course not found")
    return _parse_course(rows[0])


def load_courses() -> list[Course]:
    try:
        response = _get_supabase_client().table("courses").select("*").execute()
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        raise CourseStoreError("Supabase could not read courses") from error

    rows = response.data
    if not isinstance(rows, list):
        raise CourseStoreError("Supabase returned an invalid courses query result")
    return [_parse_course(row) for row in rows]


def persist_course_draft(course: Course) -> Course:
    try:
        response = (
            _get_supabase_client()
            .table("courses")
            .insert(course.model_dump(mode="json"))
            .select("*")
            .execute()
        )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        raise CourseStoreError("Supabase could not save the course draft") from error

    rows = response.data
    if not isinstance(rows, list) or not rows:
        raise CourseStoreError("Supabase returned an invalid course insert result")
    return _parse_course(rows[0])


def persist_course_status(course: Course) -> Course:
    try:
        response = (
            _get_supabase_client()
            .table("courses")
            .update({"status": course.status})
            .eq("course_id", str(course.course_id))
            .select("*")
            .execute()
        )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        raise CourseStoreError("Supabase could not update the course status") from error

    rows = response.data
    if not isinstance(rows, list):
        raise CourseStoreError("Supabase returned an invalid course update result")
    if not rows:
        raise LookupError("Course not found")
    return _parse_course(rows[0])
