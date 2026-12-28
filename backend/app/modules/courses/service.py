import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from supabase import Client, create_client

from .repository import (
    find_student,
    get_course_for_edit,
    get_course_lecturer_id,
    insert_student_enrollment,
    insert_topic,
    is_enrolled_student,
    list_student_courses,
    list_teaching_courses,
    list_topics,
    persist_course_material_upload,
    update_course_details,
    get_material_for_edit,
    update_material_record,
    delete_material_record,
    insert_assignment,
    list_assignments,
)
from .schemas import (
    Course,
    CourseCreateRequest,
    CourseResponse,
    CourseViewer,
    TopicCreate,
    UpdateCourseRequest,
)

_MOCK_USERS_PATH = Path(__file__).with_name("mock_users.json")
_ALLOWED_ROLES = {"lecturer", "admin"}
_VIEWER_ROLES = {"student", "lecturer", "admin"}
MAX_COURSE_MATERIAL_SIZE_BYTES = 25 * 1024 * 1024
_MATERIAL_MIME_EXTENSIONS = {
    "application/pdf": {".pdf"},
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": {".pptx"},
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
}


class CoursePersistenceNotConfigured(RuntimeError):
    pass


class InvalidCourseStatus(ValueError):
    pass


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


class MaterialUnavailableError(Exception):
    pass


class InvalidCourseMaterialError(ValueError):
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
    is_assigned_lecturer = user["role"] == "lecturer" and (
        course.course_id in taught_course_ids
        or course.lecturer_id == user_id
        or user_id in course.ta_ids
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

    ta_ids = list(dict.fromkeys(course_data.get("ta_ids", [])))
    course = Course(
        course_id=uuid4(),
        course_code=course_data["course_code"],
        title=course_data["title"],
        description=course_data.get("description", ""),
        semester=course_data["semester"],
        lecturer_id=lecturer_id,
        ta_ids=ta_ids,
        syllabus_url=course_data.get("syllabus_url", ""),
        created_at=datetime.now(timezone.utc),
        status="draft",
    )
    saved_course = persist(course)
    if not isinstance(saved_course, Course) or saved_course.course_id != course.course_id:
        raise RuntimeError("Course persistence returned an invalid result")
    return saved_course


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
        raise EnrollmentPermissionError("אין לך הרשאה לשייך סטודנטים לקורס הזה.")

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


def upload_course_material(
    access_token: str,
    course_id: UUID,
    folder_id: UUID | None,
    title: str,
    filename: str | None,
    mime_type: str | None,
    content: bytes,
) -> dict[str, Any]:
    _, user_id = get_authenticated_client(access_token)
    if not title.strip():
        raise InvalidCourseMaterialError("יש להזין כותרת לחומר הלימוד.")
    if not filename or not filename.strip():
        raise InvalidCourseMaterialError("שם הקובץ חסר.")
    if not content:
        raise InvalidCourseMaterialError("לא ניתן להעלות קובץ ריק.")
    if not mime_type or mime_type not in _MATERIAL_MIME_EXTENSIONS:
        raise InvalidCourseMaterialError(
            "סוג הקובץ אינו נתמך. ניתן להעלות PDF, DOCX, PPTX, PNG או JPG."
        )

    original_filename = Path(filename.replace("\\", "/")).name
    extension = Path(original_filename).suffix.lower()
    if extension not in _MATERIAL_MIME_EXTENSIONS[mime_type]:
        raise InvalidCourseMaterialError("סוג הקובץ אינו תואם לסיומת הקובץ.")

    safe_filename = re.sub(r"[^A-Za-z0-9._-]", "_", original_filename)
    safe_filename = safe_filename.strip("._-")[:180]
    if not safe_filename:
        safe_filename = f"upload{extension}"

    folder_path = str(folder_id) if folder_id is not None else "root"
    storage_path = f"{course_id}/{folder_path}/{uuid4()}-{safe_filename}"
    return persist_course_material_upload(
        course_id=course_id,
        folder_id=folder_id,
        user_id=user_id,
        title=title.strip(),
        original_filename=original_filename,
        storage_path=storage_path,
        mime_type=mime_type,
        content=content,
    )


# Backward-compatible in-memory flow used by the existing course-creation demo.
_courses_db: list[dict] = []
_enrollments_db: list[dict] = []


def reset_store() -> None:
    """Clear the in-memory stores used by the course creation demo tests."""
    _courses_db.clear()
    _enrollments_db.clear()


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items or []))


def create_course(payload: CourseCreateRequest) -> CourseResponse:
    for existing in _courses_db:
        if (
            existing["course_code"].lower() == payload.course_code.lower()
            and existing["semester"] == payload.semester
        ):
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
        "status": "draft",
    }
    _courses_db.append(course_record)
    for teaching_assistant_id in ta_ids:
        _enrollments_db.append(
            {
                "course_id": course_id,
                "user_id": teaching_assistant_id,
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


# ===== Materials update/delete =====
def _ensure_course_owner(client: Client, course_id: UUID, requester_id: UUID) -> None:
    owner = get_course_lecturer_id(client, course_id)
    if owner is None:
        raise CourseUnavailableError("הקורס אינו זמין.")
    if owner != requester_id:
        raise EnrollmentPermissionError("אין לך הרשאה לפעולה זו בקורס.")


def _storage_bucket_name() -> str:
    return os.getenv("SUPABASE_MATERIALS_BUCKET") or "course_materials"


def _storage_upload(client: Client, bucket: str, path: str, data: bytes, content_type: str | None) -> None:
    client.storage.from_(bucket).upload(path, data, {"content-type": content_type or "application/octet-stream", "upsert": True})


def _storage_remove(client: Client, bucket: str, path: str) -> None:
    # remove expects a list
    client.storage.from_(bucket).remove([path])


def _storage_public_url(client: Client, bucket: str, path: str) -> str | None:
    res = client.storage.from_(bucket).get_public_url(path)
    if isinstance(res, dict):
        return res.get("publicURL") or res.get("publicUrl") or res.get("public_url")
    return str(res) if res else None

def _storage_signed_url(client: Client, bucket: str, path: str, expires_in: int = 3600) -> str | None:
    """Create a short-lived signed URL for a private object."""
    res = client.storage.from_(bucket).create_signed_url(path, expires_in)
    if isinstance(res, dict):
        # supabase-py may return different key casings
        return res.get("signedURL") or res.get("signedUrl") or res.get("signed_url") or res.get("url")
    return str(res) if res else None



def update_material(
    access_token: str,
    course_id: UUID,
    material_id: UUID,
    changes: dict,
    new_file: tuple[bytes, str | None, str] | None,
) -> dict:
    client, requester_id = get_authenticated_client(access_token)
    _ensure_course_owner(client, course_id, requester_id)

    existing = get_material_for_edit(client, course_id, material_id)
    if existing is None:
        raise MaterialUnavailableError("החומר אינו קיים או לא זמין.")

    to_update: dict = {}
    # Only allow specific fields
    for key in ("title", "description", "topic_id"):
        if key in changes and changes[key] is not None:
            to_update[key] = changes[key]

    bucket = _storage_bucket_name()
    if new_file is not None:
        file_bytes, content_type, filename = new_file
        # Build a deterministic path per material, keep last filename segment
        safe_name = filename or "file"
        path = f"{course_id}/{material_id}/{safe_name}"
        _storage_upload(client, bucket, path, file_bytes, content_type)
        public_url = _storage_public_url(client, bucket, path)
        to_update["file_path"] = path
        to_update["file_url"] = public_url

        old_path = existing.get("file_path")
        if old_path and old_path != path:
            try:
                _storage_remove(client, bucket, old_path)
            except Exception:
                # Best-effort cleanup; ignore storage removal errors
                pass

    updated = update_material_record(client, course_id, material_id, to_update)
    if updated is None:
        # If concurrently deleted or unauthorized change filtered
        raise MaterialUnavailableError("החומר אינו קיים או לא זמין.")
    return updated


def delete_material(
    access_token: str,
    course_id: UUID,
    material_id: UUID,
) -> None:
    client, requester_id = get_authenticated_client(access_token)
    _ensure_course_owner(client, course_id, requester_id)

    existing = get_material_for_edit(client, course_id, material_id)
    if existing is None:
        raise MaterialUnavailableError("החומר אינו קיים או לא זמין.")

    # Delete DB row first; if it fails, we won't orphan by mistake later
    delete_material_record(client, course_id, material_id)

    # Best-effort remove file from storage
    bucket = _storage_bucket_name()
    old_path = existing.get("file_path")
    if old_path:
        try:
            _storage_remove(client, bucket, old_path)
        except Exception:
            pass


def _assignments_bucket_name() -> str:
    return os.getenv("SUPABASE_ASSIGNMENTS_BUCKET") or "course_assignments"


def create_assignment(
    access_token: str,
    course_id: UUID,
    title: str,
    description: str | None,
    due_date: datetime,
    attachment: tuple[bytes, str | None, str | None] | None = None,
) -> dict:
    client, requester_id = get_authenticated_client(access_token)
    _ensure_course_owner(client, course_id, requester_id)

    if not isinstance(title, str) or not title.strip():
        raise ValueError("יש להזין כותרת למטלה.")

    attachment_path: str | None = None

    if attachment is not None:
        file_bytes, mime_type, filename = attachment
        if not file_bytes:
            raise ValueError("לא ניתן להעלות קובץ ריק.")
        if not mime_type or mime_type not in _MATERIAL_MIME_EXTENSIONS:
            raise ValueError("סוג הקובץ אינו נתמך. ניתן להעלות PDF, DOCX, PPTX, PNG או JPG.")
        original_filename = Path((filename or "file").replace("\\", "/")).name
        extension = Path(original_filename).suffix.lower()
        if extension not in _MATERIAL_MIME_EXTENSIONS[mime_type]:
            raise ValueError("סוג הקובץ אינו תואם לסיומת הקובץ.")

        safe_filename = re.sub(r"[^A-Za-z0-9._-]", "_", original_filename).strip("._-")[:180]
        if not safe_filename:
            safe_filename = f"upload{extension}"

        path = f"{course_id}/{uuid4()}-{safe_filename}"
        bucket = _assignments_bucket_name()
        _storage_upload(client, bucket, path, file_bytes, mime_type)
        # נשמור רק את הנתיב בדאטה-בייס; לא נשתמש ב-public URL
        attachment_path = path

    # Ensure UTC ISO format for due_date
    if due_date.tzinfo is None:
        due_utc = due_date.replace(tzinfo=timezone.utc)
    else:
        due_utc = due_date.astimezone(timezone.utc)

    payload = {
        "course_id": str(course_id),
        "title": title.strip(),
        "description": description,
        "due_date": due_utc.isoformat(),
        "attachment_path": attachment_path,
        "attachment_url": None,  # לא נשמור URL פומבי בטבלה
        "created_by": str(requester_id),
    }

    record = insert_assignment(client, payload)

    # החזרת Signed URL קצר-חיים למשתמש המורשה
    if isinstance(record, dict) and record.get("attachment_path"):
        signed = _storage_signed_url(client, _assignments_bucket_name(), record["attachment_path"])
        record = {**record, "attachment_url": signed}

    return record


def get_assignments(access_token: str, course_id: UUID) -> list[dict]:
    client = topic_client(access_token, course_id, writing=False)
    rows = list_assignments(client, course_id)
    bucket = _assignments_bucket_name()
    result: list[dict] = []
    for row in rows:
        if isinstance(row, dict) and row.get("attachment_path"):
            signed = _storage_signed_url(client, bucket, row["attachment_path"])
            result.append({**row, "attachment_url": signed})
        else:
            result.append(row)
    return result