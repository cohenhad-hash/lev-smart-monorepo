"""Server-side submission validation independent of the assignment schema."""
from datetime import datetime
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

MAX_SUBMISSION_BYTES = 10_000_000
FORMATS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


class InvalidSubmission(ValueError):
    pass


class SubmissionTooLarge(InvalidSubmission):
    pass


def validate_file(filename: str, content_type: str | None, data: bytes) -> str:
    """Validate limit, filename, MIME/extension and basic content signature.

    Return canonical MIME; caller must still require authorization and private
    storage. This validation does not claim that a document is malware-free.
    """
    if not isinstance(data, bytes) or not data:
        raise InvalidSubmission("Empty or invalid file")
    if len(data) > MAX_SUBMISSION_BYTES:
        raise SubmissionTooLarge("File exceeds 10 MB")
    if (not isinstance(filename, str) or not filename.strip() or len(filename) > 255
            or "/" in filename or chr(92) in filename
            or any(ord(c) < 32 or ord(c) == 127 for c in filename)):
        raise InvalidSubmission("Invalid filename")
    suffix = PurePosixPath(filename).suffix.lower()
    mime = FORMATS.get(suffix)
    if not mime or (content_type and content_type != mime):
        raise InvalidSubmission("Unsupported type or mismatched extension")

    if suffix == ".pdf":
        valid = data.startswith(b"%PDF-")
    elif suffix == ".png":
        valid = data.startswith(b"\x89PNG\r\n\x1a\n")
    elif suffix in (".jpg", ".jpeg"):
        valid = data.startswith(b"\xff\xd8\xff")
    else:
        # Check the package directory without extracting arbitrary archive data.
        required = "word/document.xml" if suffix == ".docx" else "ppt/presentation.xml"
        try:
            with ZipFile(BytesIO(data)) as archive:
                names = set(archive.namelist())
                valid = "[Content_Types].xml" in names and required in names
        except (BadZipFile, OSError, ValueError):
            valid = False
    if not valid:
        raise InvalidSubmission("File content does not match its type")
    return mime


def submission_status(submitted_at: datetime | None, due_at: datetime | None) -> str:
    """Shared status semantics for US82; timestamps must be trusted UTC/aware."""
    if submitted_at is None:
        return "not_submitted"
    if submitted_at.tzinfo is None or submitted_at.utcoffset() is None:
        raise ValueError("submitted_at must be timezone aware")
    if due_at is None:
        return "submitted"
    if due_at.tzinfo is None or due_at.utcoffset() is None:
        raise ValueError("due_at must be timezone aware")
    return "submitted_late" if submitted_at > due_at else "submitted"


class SubmissionForbidden(PermissionError):
    pass


def require_submission_permission(*, authenticated_user_id: str, requested_course_id: str,
                                  assignment_course_id: str | None, enrollment_user_id: str | None,
                                  enrollment_course_id: str | None, enrollment_role: str | None,
                                  course_status: str, assignment_available: bool) -> None:
    """Only trusted auth and database facts belong here, never request-body roles.

    This pure guard is not a replacement for authenticated DB queries or RLS.
    A late assignment remains eligible if it is otherwise available.
    """
    if not (authenticated_user_id and requested_course_id
            and assignment_course_id == requested_course_id
            and enrollment_user_id == authenticated_user_id
            and enrollment_course_id == requested_course_id
            and enrollment_role == "student"
            and course_status == "published"
            and assignment_available is True):
        raise SubmissionForbidden("Submission not permitted")
