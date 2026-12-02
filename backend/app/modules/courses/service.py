import os
from uuid import UUID

from postgrest.exceptions import APIError
from supabase import Client, create_client

from .repository import (
    get_course_for_edit,
    get_course_lecturer_id,
    insert_student_enrollment,
    list_student_courses,
    update_course_details,
)
from .schemas import UpdateCourseRequest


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
    user_id: UUID,
    requester_id: UUID,
) -> None:
    lecturer_id = get_course_lecturer_id(client, course_id)
    if lecturer_id != requester_id:
        raise EnrollmentPermissionError(
            "אין לך הרשאה לשייך סטודנטים לקורס הזה."
        )

    try:
        insert_student_enrollment(client, course_id, user_id)
    except APIError as exc:
        if exc.code == "23505":
            raise StudentAlreadyEnrolledError(
                "הסטודנט כבר משויך לקורס."
            ) from exc
        raise


def enroll_student_with_token(
    access_token: str,
    course_id: UUID,
    user_id: UUID,
) -> None:
    client, requester_id = get_authenticated_client(access_token)
    enroll_student(client, course_id, user_id, requester_id)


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