"""US72 real Supabase persistence; never trust client-supplied student IDs."""
import logging
import os
from uuid import UUID, uuid4

from postgrest.exceptions import APIError
from supabase import create_client

from app.modules.courses.service import get_authenticated_client
from .validation import validate_file, require_submission_permission, SubmissionForbidden

logger = logging.getLogger(__name__)
BUCKET = "assignment-submissions"
TABLE = "assignment_submissions"
RECEIPT_FIELDS = "id,course_id,assignment_id,original_filename,mime_type,size_bytes,submitted_at"


class SubmissionConflict(Exception):
    pass


class SubmissionStoreUnavailable(Exception):
    pass


def server_client():
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise SubmissionStoreUnavailable("Submission storage is not configured.")
    return create_client(url, key)


def first(query):
    rows = query.limit(1).execute().data
    return rows[0] if rows else None


def authorize_student(token: str, course_id: UUID, assignment_id: UUID):
    client, student_id = get_authenticated_client(token)
    cid, aid, sid = str(course_id), str(assignment_id), str(student_id)
    course = first(client.table("courses").select("course_id,status").eq("course_id", cid))
    enrollment = first(client.table("course_enrollments").select("user_id,course_id,role")
                       .eq("course_id", cid).eq("user_id", sid).eq("role", "student"))
    assignment = first(client.table("assignments").select("id,course_id,due_date")
                       .eq("id", aid).eq("course_id", cid))
    require_submission_permission(
        authenticated_user_id=sid, requested_course_id=cid,
        assignment_course_id=assignment.get("course_id") if assignment else None,
        enrollment_user_id=enrollment.get("user_id") if enrollment else None,
        enrollment_course_id=enrollment.get("course_id") if enrollment else None,
        enrollment_role=enrollment.get("role") if enrollment else None,
        course_status=course.get("status") if course else None,
        assignment_available=assignment is not None,
    )
    return client, student_id


def own_receipt(client, student_id: UUID, course_id: UUID, assignment_id: UUID):
    return first(client.table(TABLE).select(RECEIPT_FIELDS)
                 .eq("student_id", str(student_id)).eq("course_id", str(course_id))
                 .eq("assignment_id", str(assignment_id)))


def get_my_submission(token: str, course_id: UUID, assignment_id: UUID):
    client, student_id = authorize_student(token, course_id, assignment_id)
    return own_receipt(client, student_id, course_id, assignment_id)


def submit_file(token: str, course_id: UUID, assignment_id: UUID, filename: str,
                content_type: str | None, data: bytes):
    client, student_id = authorize_student(token, course_id, assignment_id)
    mime = validate_file(filename, content_type, data)
    if own_receipt(client, student_id, course_id, assignment_id):
        raise SubmissionConflict("One submission already exists.")
    submission_id = uuid4()
    storage_path = f"{course_id}/{assignment_id}/{student_id}/{submission_id}"
    try:
        service = server_client()
        bucket = service.storage.from_(BUCKET)
        bucket.upload(storage_path, data, {"content-type": mime, "upsert": "false"})
    except Exception as exc:
        # Unknown upload outcomes can leave an orphan; never report success.
        logger.warning("Submission upload failed for %s", submission_id)
        raise SubmissionStoreUnavailable("Submission storage unavailable.") from exc
    row = {"id": str(submission_id), "course_id": str(course_id),
           "assignment_id": str(assignment_id), "student_id": str(student_id),
           "original_filename": filename, "mime_type": mime, "size_bytes": len(data),
           "storage_path": storage_path}
    try:
        rows = service.table(TABLE).insert(row).select(RECEIPT_FIELDS).execute().data
    except APIError as exc:
        # A specific DB rejection (not a transport timeout) means no row was inserted.
        # Clean up only this request's unique object.
        if exc.code in ("23505", "42501", "23514", "23503", "22001", "23502"):
            try:
                bucket.remove([storage_path])
            except Exception:
                logger.warning("Submission object cleanup failed for %s", submission_id)
        else:
            logger.warning("Submission database outcome not confirmed for %s", submission_id)
        if exc.code == "23505":
            raise SubmissionConflict("One submission already exists.") from exc
        if exc.code == "42501":
            raise SubmissionForbidden("Submission no longer permitted.") from exc
        raise SubmissionStoreUnavailable("Submission database rejected save.") from exc
    except Exception as exc:
        # A lost reply may follow a committed INSERT. Do not delete a possibly
        # referenced object. Client reloads receipt before another attempt.
        logger.warning("Submission database outcome unknown for %s", submission_id)
        raise SubmissionStoreUnavailable("Check submission state and retry.") from exc
    if not isinstance(rows, list) or len(rows) != 1 or rows[0].get("id") != str(submission_id):
        raise SubmissionStoreUnavailable("No confirmed database receipt.")
    return rows[0]
