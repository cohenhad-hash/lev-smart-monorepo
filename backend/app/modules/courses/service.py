import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from postgrest.exceptions import APIError
from supabase import Client, create_client

from .repository import (
    find_student,
    insert_topic,
    is_enrolled_student,
    list_topics,
    list_teaching_courses,
    get_course_for_edit,
    get_course_lecturer_id,
    insert_student_enrollment,
    list_student_courses,
    update_course_details,
)
from .schemas import CourseCreateRequest, CourseResponse, TopicCreate, UpdateCourseRequest


class StudentNotFoundError(Exception):
    pass


class EnrollmentPermissionError(Exception):
    pass


class StudentAlreadyEnrolledError(Exception):
    pass


class EnrollmentConfigurationError(Exception):
    pass


class EnrollmentAuthenticationError(Exception):
    pass


class CourseNotEditableError(Exception):
    pass


def get_authenticated_client(access_token: str) -> tuple[Client, UUID]:
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_ANON_KEY")

    if not supabase_url or not supabase_key:
        raise EnrollmentConfigurationError("Supabase configuration is missing.")

    client = create_client(supabase_url, supabase_key)
    response = client.auth.get_user(access_token)

    if response is None or response.user is None:
        raise EnrollmentAuthenticationError("Authentication is required.")

    client.postgrest.auth(access_token)
    return client, UUID(str(response.user.id))


def enroll_student(
    client: Client,
    course_id: UUID,
    user_id: UUID | str,
    requester_id: UUID,
) -> None:
    lecturer_id = get_course_lecturer_id(client, course_id)
    if lecturer_id != requester_id:
        raise EnrollmentPermissionError(
            "אין לך הרשאה לשייך סטודנטים לקורס הזה."
        )

    student_id = find_student(client, user_id)
    if student_id is None:
        raise StudentNotFoundError("לא נמצא חשבון סטודנט מתאים.")

    try:
        insert_student_enrollment(client, course_id, student_id)
    except APIError as exc:
        if exc.code == "23505":
            raise StudentAlreadyEnrolledError(
                "הסטודנט כבר משויך לקורס."
            ) from exc
        raise


def enroll_student_with_token(
    access_token: str,
    course_id: UUID,
    user_id: UUID | str,
) -> None:
    client, requester_id = get_authenticated_client(access_token)
    enroll_student(client, course_id, user_id, requester_id)


def get_teaching_courses(access_token: str) -> list[dict]:
    client, lecturer_id = get_authenticated_client(access_token)
    return list_teaching_courses(client, lecturer_id)


def get_my_courses(access_token: str) -> list[dict]:
    client, student_id = get_authenticated_client(access_token)
    return list_student_courses(client, student_id)


def get_editable_course(access_token: str, course_id: UUID) -> dict:
    client, lecturer_id = get_authenticated_client(access_token)
    course = get_course_for_edit(client, course_id, lecturer_id)

    if course is None:
        raise CourseNotEditableError("הקורס אינו זמין לעריכה.")

    return course


def update_editable_course(
    access_token: str,
    course_id: UUID,
    request: UpdateCourseRequest,
) -> dict:
    client, lecturer_id = get_authenticated_client(access_token)
    course = update_course_details(
        client,
        course_id,
        lecturer_id,
        request.model_dump(mode="json"),
    )

    if course is None:
        raise CourseNotEditableError("הקורס אינו זמין לעריכה.")

    return course


# The course creation demo uses mock staff IDs and an in-memory store.
_courses_db: list[dict] = []
_enrollments_db: list[dict] = []  # stores {"course_id", "user_id", "role", "enrolled_at"}


def reset_store() -> None:
    """Clear the in-memory stores (for tests)."""
    _courses_db.clear()
    _enrollments_db.clear()


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen = set()
    result: list[str] = []
    for x in items or []:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result


def create_course(payload: CourseCreateRequest) -> CourseResponse:
    # Check duplicates: same (course_code, semester), case-insensitive for course_code
    for c in _courses_db:
        if c["course_code"].lower() == payload.course_code.lower() and c["semester"] == payload.semester:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Course with this code already exists for this semester",
            )

    course_id = str(uuid4())
    created_at = datetime.now(timezone.utc)

    ta_ids = _dedupe_preserve_order(payload.ta_ids)

    course_record = {
        "id": course_id,
        "course_code": payload.course_code,
        "title": payload.title,
        "description": payload.description,
        "semester": payload.semester,
        "lecturer_id": payload.lecturer_id,
        "ta_ids": ta_ids,
        "syllabus_url": payload.syllabus_url or "",
        "created_at": created_at,
    }

    _courses_db.append(course_record)

    # Record each TA enrollment
    for ta in ta_ids:
        _enrollments_db.append(
            {
                "course_id": course_id,
                "user_id": ta,
                "role": "ta",
                "enrolled_at": created_at,
            }
        )

    return CourseResponse(**course_record)


def list_courses() -> list[CourseResponse]:
    return [CourseResponse(**c) for c in _courses_db]


class CourseUnavailableError(Exception):
    pass


def topic_client(token: str, course_id: UUID, *, writing: bool) -> Client:
    client, user_id = get_authenticated_client(token)
    owner = get_course_lecturer_id(client, course_id)
    if owner is None:
        raise CourseUnavailableError("הקורס אינו זמין.")
    if owner != user_id and (writing or not is_enrolled_student(client, course_id, user_id)):
        raise EnrollmentPermissionError("אין לך הרשאה לפעולה זו בקורס.")
    return client


def create_topic(token: str, course_id: UUID, request: TopicCreate) -> dict:
    client = topic_client(token, course_id, writing=True)
    return insert_topic(client, course_id, request.name)


def get_topics(token: str, course_id: UUID) -> list[dict]:
    client = topic_client(token, course_id, writing=False)
    return list_topics(client, course_id)
