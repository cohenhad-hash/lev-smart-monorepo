import logging
import os
from functools import lru_cache
from typing import Any
from uuid import UUID

import httpx
from postgrest.exceptions import APIError
from pydantic import ValidationError
from supabase import Client, SupabaseException, create_client
from storage3.utils import StorageException

from .schemas import Course

logger = logging.getLogger(__name__)
COURSE_EDIT_FIELDS = "course_id, course_code, title, description, semester, syllabus_url"


class CourseStoreNotConfigured(RuntimeError):
    pass


class CourseStoreError(RuntimeError):
    pass


class CourseMaterialPermissionError(Exception):
    pass


class CourseFolderNotFoundError(Exception):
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
    course_data = course.model_dump(mode="json")
    try:
        response = (
            _get_supabase_client()
            .table("courses")
            .insert(course_data)
            .select("*")
            .execute()
        )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        logger.exception("Supabase insert failed while saving course draft: %s", error)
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


def insert_student_enrollment(client: Client, course_id: UUID, user_id: UUID) -> None:
    client.table("course_enrollments").insert(
        {
            "course_id": str(course_id),
            "user_id": str(user_id),
            "role": "student",
        },
        returning="minimal",
    ).execute()


def get_course_lecturer_id(client: Client, course_id: UUID) -> UUID | None:
    result = (
        client.table("courses")
        .select("lecturer_id")
        .eq("course_id", str(course_id))
        .limit(1)
        .execute()
    )
    if not result.data:
        return None
    return UUID(result.data[0]["lecturer_id"])


def list_student_courses(client: Client, student_id: UUID) -> list[dict]:
    result = (
        client.table("course_enrollments")
        .select("courses!inner(course_id, course_code, title, lecturer_id)")
        .eq("user_id", str(student_id))
        .eq("role", "student")
        .execute()
    )

    courses = [row["courses"] for row in result.data]
    if not courses:
        return []

    # Team 2 has no foreign key between courses.lecturer_id and users.
    ids = sorted({course["lecturer_id"] for course in courses})
    profiles = (
        client.table("users").select("id, fullName, email").in_("id", ids).execute()
    )
    lecturers = {row["id"]: row for row in profiles.data}
    summaries = []
    for course in courses:
        lecturer = lecturers.get(course["lecturer_id"], {})
        summaries.append({
            "course_id": course.get("course_id") or course.get("id"),
            "title": course["title"],
            "course_code": course["course_code"],
            "lecturer_name": lecturer.get("fullName"),
            "lecturer_email": lecturer.get("email"),
        })
    return summaries


def list_teaching_courses(client: Client, lecturer_id: UUID) -> list[dict]:
    return (
        client.table("courses").select("course_id, course_code, title")
        .eq("lecturer_id", str(lecturer_id)).order("title").execute().data
    )


def find_student(client: Client, identifier: UUID | str) -> UUID | None:
    query = client.table("users").select("id").eq("role", "student")
    if isinstance(identifier, UUID):
        query = query.eq("id", str(identifier))
    else:
        query = query.eq("email", identifier.lower())
    rows = query.limit(1).execute().data
    return UUID(rows[0]["id"]) if rows else None


def get_course_for_edit(
    client: Client, course_id: UUID, lecturer_id: UUID
) -> dict | None:
    result = (
        client.table("courses")
        .select(COURSE_EDIT_FIELDS)
        .eq("course_id", str(course_id))
        .eq("lecturer_id", str(lecturer_id))
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def update_course_details(
    client: Client,
    course_id: UUID,
    lecturer_id: UUID,
    changes: dict[str, str | None],
) -> dict | None:
    db_changes = {
        key: (value or "") if key in {"description", "semester", "syllabus_url"} else value
        for key, value in changes.items()
    }
    result = (
        client.table("courses")
        .update(db_changes)
        .eq("course_id", str(course_id))
        .eq("lecturer_id", str(lecturer_id))
        .select(COURSE_EDIT_FIELDS)
        .execute()
    )
    return result.data[0] if result.data else None


def persist_course_material_upload(
    *,
    course_id: UUID,
    folder_id: UUID | None,
    user_id: UUID,
    title: str,
    original_filename: str,
    storage_path: str,
    mime_type: str,
    content: bytes,
) -> dict[str, Any]:
    client = _get_supabase_client()

    try:
        course_result = (
            client.table("courses")
            .select("lecturer_id, ta_ids")
            .eq("course_id", str(course_id))
            .limit(1)
            .execute()
        )
        courses = course_result.data
        if not isinstance(courses, list):
            raise CourseStoreError(
                "Supabase returned an invalid course permission result"
            )
        if not courses:
            raise CourseMaterialPermissionError(
                "אין לך הרשאה להעלות חומרי לימוד לקורס הזה."
            )
        if not isinstance(courses[0], dict):
            raise CourseStoreError(
                "Supabase returned an invalid course permission result"
            )

        course = courses[0]
        is_lecturer = str(course.get("lecturer_id")) == str(user_id)
        teaching_assistants = course.get("ta_ids") or []
        is_assigned_ta = str(user_id) in {str(value) for value in teaching_assistants}
        if not (is_lecturer or is_assigned_ta):
            enrollment_result = (
                client.table("course_enrollments")
                .select("role")
                .eq("course_id", str(course_id))
                .eq("user_id", str(user_id))
                .eq("role", "ta")
                .limit(1)
                .execute()
            )
            if not enrollment_result.data:
                raise CourseMaterialPermissionError(
                    "אין לך הרשאה להעלות חומרי לימוד לקורס הזה."
                )

        if folder_id is not None:
            folder_result = (
                client.table("course_folders")
                .select("id")
                .eq("id", str(folder_id))
                .eq("course_id", str(course_id))
                .limit(1)
                .execute()
            )
            if not folder_result.data:
                raise CourseFolderNotFoundError(
                    "התיקייה לא קיימת בקורס המבוקש."
                )
    except (APIError, httpx.HTTPError, SupabaseException) as error:
        raise CourseStoreError("Supabase could not validate the course material upload") from error

    bucket = client.storage.from_("course-materials")
    try:
        bucket.upload(
            storage_path,
            content,
            {"content-type": mime_type, "upsert": "false"},
        )
    except (APIError, httpx.HTTPError, SupabaseException, StorageException) as error:
        raise CourseStoreError("Supabase Storage could not save the course material") from error

    material_data = {
        "course_id": str(course_id),
        "folder_id": str(folder_id) if folder_id else None,
        "title": title,
        "original_filename": original_filename,
        "storage_path": storage_path,
        "mime_type": mime_type,
        "size_bytes": len(content),
        "uploaded_by": str(user_id),
    }
    try:
        response = (
            client.table("course_materials")
            .insert(material_data)
            .select("*")
            .execute()
        )
        rows = response.data
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            raise CourseStoreError(
                "Supabase returned an invalid course material insert result"
            )
        return rows[0]
    except (APIError, httpx.HTTPError, SupabaseException, CourseStoreError) as error:
        try:
            bucket.remove([storage_path])
        except (APIError, httpx.HTTPError, SupabaseException, StorageException):
            logger.exception(
                "Storage rollback failed for course material path %s",
                storage_path,
            )
        if isinstance(error, CourseStoreError):
            raise
        raise CourseStoreError("Supabase could not save the course material record") from error


def is_enrolled_student(client: Client, course_id: UUID, user_id: UUID) -> bool:
    result = (
        client.table("course_enrollments")
        .select("id")
        .eq("course_id", str(course_id))
        .eq("user_id", str(user_id))
        .eq("role", "student")
        .limit(1)
        .execute()
    )
    return bool(result.data)


def insert_topic(client: Client, course_id: UUID, name: str) -> dict:
    result = (
        client.table("course_topics")
        .insert({"course_id": str(course_id), "name": name})
        .execute()
    )
    return result.data[0]


def list_topics(client: Client, course_id: UUID) -> list[dict]:
    return (
        client.table("course_topics")
        .select("id, course_id, name")
        .eq("course_id", str(course_id))
        .order("created_at")
        .order("id")
        .execute()
        .data
    )


def get_material_for_edit(client: Client, course_id: UUID, material_id: UUID) -> dict | None:
    result = (
        client.table("course_materials")
        .select("id, course_id, title, description, topic_id, file_path, file_url")
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def update_material_record(
    client: Client,
    course_id: UUID,
    material_id: UUID,
    changes: dict,
) -> dict | None:
    result = (
        client.table("course_materials")
        .update(changes)
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .select("id, course_id, title, description, topic_id, file_url")
        .execute()
    )
    return result.data[0] if result.data else None


def delete_material_record(client: Client, course_id: UUID, material_id: UUID) -> bool:
    # We fetch first in service to know file_path; here we just delete the row.
    result = (
        client.table("course_materials")
        .delete()
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .execute()
    )
    # If the row did not exist, the service will already have raised 404 on fetch.
    return True


ASSIGNMENT_FIELDS = (
    "id, course_id, title, description, due_date, "
    "attachment_path, attachment_url, created_by, created_at, updated_at"
)


def insert_assignment(client: Client, payload: dict) -> dict:
    result = (
        client.table("assignments")
        .insert(payload)
        .select(ASSIGNMENT_FIELDS)
        .execute()
    )
    return result.data[0]


def list_assignments(client: Client, course_id: UUID) -> list[dict]:
    return (
        client.table("assignments")
        .select(ASSIGNMENT_FIELDS)
        .eq("course_id", str(course_id))
        .order("due_date")
        .order("created_at")
        .execute()
        .data
    )


def published_course(client: Client, course_id: UUID) -> bool:
    rows = client.table("courses").select("status").eq("course_id", str(course_id)).limit(1).execute().data
    return bool(rows) and str(rows[0].get("status")).lower() == "published"


def material_folders(client: Client, course_id: UUID):
    return (client.table("course_folders").select("id, name, course_id")
            .eq("course_id", str(course_id)).order("name").execute().data)


def read_materials(
    client: Client, course_id: UUID, material_id: UUID | None = None, *, file_only=False
) -> list[dict]:
    query = (
        client.table("course_materials")
        .select("storage_path, folder_id, original_filename, mime_type" if file_only else
                "id, title, original_filename, folder_id, mime_type, size_bytes, created_at")
        .eq("course_id", str(course_id))
    )
    if material_id is not None:
        return query.eq("id", str(material_id)).limit(1).execute().data
    return query.order("created_at", desc=True).order("id").execute().data