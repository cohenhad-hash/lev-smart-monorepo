import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from .schemas import Course

_MOCK_USERS_PATH = Path(__file__).with_name("mock_users.json")
_ALLOWED_ROLES = {"lecturer", "admin"}


class CoursePersistenceNotConfigured(RuntimeError):
    pass


class InvalidCourseStatus(ValueError):
    pass


def _find_user(user_id: UUID, users_path: Path) -> dict[str, Any] | None:
    with users_path.open(encoding="utf-8") as users_file:
        users = json.load(users_file)

    if not isinstance(users, list):
        raise ValueError("mock_users.json must contain a list of users")

    for user in users:
        if not isinstance(user, dict) or "id" not in user or "role" not in user:
            raise ValueError("Each mock user must have id and role fields")
        try:
            matches_user = UUID(user["id"]) == user_id
        except (TypeError, ValueError) as error:
            raise ValueError("Each mock user must have a valid UUID id") from error
        if matches_user:
            return user

    return None


def _user_can_save_course(user_id: UUID, users_path: Path) -> bool:
    user = _find_user(user_id, users_path)
    return user is not None and user["role"] in _ALLOWED_ROLES


def _uuid_set(values: Any) -> set[UUID]:
    if not isinstance(values, (list, tuple, set)):
        return set()

    identifiers = set()
    for value in values:
        try:
            identifiers.add(value if isinstance(value, UUID) else UUID(str(value)))
        except (TypeError, ValueError):
            continue
    return identifiers


def filter_courses_for_user(
    user: Mapping[str, Any],
    courses: Iterable[Course],
) -> list[Course]:
    """Return only courses visible to the supplied mock or authenticated user."""
    try:
        user_id = UUID(str(user["id"]))
    except (KeyError, TypeError, ValueError):
        return []

    role = user.get("role")
    if role == "admin":
        return list(courses)

    if role == "student":
        enrolled_course_ids = _uuid_set(user.get("enrolledCourseIds"))
        return [
            course
            for course in courses
            if course.status == "published" and course.course_id in enrolled_course_ids
        ]

    if role != "lecturer":
        return []

    taught_course_ids = _uuid_set(user.get("taughtCourseIds"))
    return [
        course
        for course in courses
        if course.course_id in taught_course_ids
        or course.lecturer_id == user_id
        or user_id in course.ta_ids
    ]


def update_course_status(
    course_id: UUID,
    user_id: UUID,
    status: Literal["draft", "published"],
    persist: Callable[[Course], Course] | None = None,
    load: Callable[[UUID], Course] | None = None,
    users_path: Path = _MOCK_USERS_PATH,
) -> Course:
    """Authorize a course status change and persist through the supplied adapter."""
    if status not in {"draft", "published"}:
        raise InvalidCourseStatus("Status must be draft or published")

    user = _find_user(user_id, users_path)
    if user is None:
        raise PermissionError("User is not authorized to update courses")

    if load is None or persist is None:
        raise CoursePersistenceNotConfigured("Course storage is not configured")
    course = load(course_id)

    is_admin = user["role"] == "admin"
    is_assigned_lecturer = (
        user["role"] == "lecturer"
        and (course.lecturer_id == user_id or user_id in course.ta_ids)
    )
    if not (is_admin or is_assigned_lecturer):
        raise PermissionError("Only the course lecturer or an admin can update its status")

    updated_course = course.model_copy(update={"status": status})
    saved_course = persist(updated_course)
    if not isinstance(saved_course, Course) or saved_course.course_id != course_id:
        raise RuntimeError("Course persistence returned an invalid result")
    return saved_course


def save_course(
    course_data: Mapping[str, Any],
    saving_user_id: UUID,
    persist: Callable[[Course], None],
    users_path: Path = _MOCK_USERS_PATH,
) -> Course:
    """Validate authorization and course data, then persist using the provided repository."""
    if not _user_can_save_course(saving_user_id, users_path):
        raise PermissionError("Only lecturers and admins can save courses")

    course = Course(**course_data)
    persist(course)
    return course
