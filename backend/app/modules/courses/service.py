import json
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from .schemas import Course, CourseViewer

_MOCK_USERS_PATH = Path(__file__).with_name("mock_users.json")
_ALLOWED_ROLES = {"lecturer", "admin"}
_VIEWER_ROLES = {"student", "lecturer", "admin"}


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


def get_courses_for_user(
    user_id: UUID,
    load: Callable[[], list[Course]] | None = None,
    users_path: Path = _MOCK_USERS_PATH,
) -> tuple[CourseViewer, list[Course]]:
    user = _find_user(user_id, users_path)
    if user is None or user.get("role") not in _VIEWER_ROLES:
        raise PermissionError("User is not authorized to view courses")
    if load is None:
        raise CoursePersistenceNotConfigured("Course storage is not configured")

    viewer = CourseViewer(
        id=user_id,
        role=user["role"],
        taughtCourseIds=_uuid_set(user.get("taughtCourseIds")),
    )
    return viewer, filter_courses_for_user(user, load())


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
    taught_course_ids = _uuid_set(user.get("taughtCourseIds"))
    is_assigned_lecturer = (
        user["role"] == "lecturer"
        and (
            course.course_id in taught_course_ids
            or course.lecturer_id == user_id
            or user_id in course.ta_ids
        )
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
    persist: Callable[[Course], Course] | None = None,
    users_path: Path = _MOCK_USERS_PATH,
) -> Course:
    """Create and persist a draft course for an authorized lecturer or admin."""
    user = _find_user(saving_user_id, users_path)
    if user is None or user.get("role") not in _ALLOWED_ROLES:
        raise PermissionError("Only lecturers and admins can save courses")
    if persist is None:
        raise CoursePersistenceNotConfigured("Course storage is not configured")

    requested_lecturer_id = course_data.get("lecturer_id")
    if user["role"] == "lecturer":
        if requested_lecturer_id is not None and UUID(str(requested_lecturer_id)) != saving_user_id:
            raise PermissionError("Lecturers can only save their own courses")
        lecturer_id = saving_user_id
    else:
        if requested_lecturer_id is None:
            raise ValueError("An admin must assign a lecturer to the course")
        lecturer_id = UUID(str(requested_lecturer_id))

    course = Course(
        course_id=uuid4(),
        course_code=course_data["course_code"],
        title=course_data["title"],
        description=course_data.get("description", ""),
        semester=course_data["semester"],
        lecturer_id=lecturer_id,
        ta_ids=course_data.get("ta_ids", []),
        syllabus_url=course_data.get("syllabus_url", ""),
        created_at=datetime.now(timezone.utc),
        status="draft",
    )
    saved_course = persist(course)
    if not isinstance(saved_course, Course) or saved_course.course_id != course.course_id:
        raise RuntimeError("Course persistence returned an invalid result")
    return saved_course
