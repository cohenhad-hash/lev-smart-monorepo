from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Literal
from uuid import uuid4

Role = Literal["student", "lecturer"]


class AccessDeniedError(PermissionError):
    """Raised when a user is not allowed to access or manage a file."""


class StoredFileNotFoundError(FileNotFoundError):
    """Raised when a stored file record cannot be found."""


@dataclass
class SubmissionFileRecord:
    file_id: str
    file_name: str
    file_size: int
    file_type: str
    student_id: str
    assignment_id: str
    uploaded_at: datetime
    storage_path: str
    raw_bytes: bytes


def _sanitize_filename(filename: str) -> str:
    base_name = Path(filename or "submission").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return cleaned or "submission"


class MockSubmissionRepository:
    """In-memory mock repository simulating a private bucket and file metadata."""

    def __init__(self, bucket_name: str = "private-submissions") -> None:
        self.bucket_name = bucket_name
        self._records: dict[str, SubmissionFileRecord] = {}

    def save_submission_file(
        self,
        *,
        filename: str,
        content_type: str,
        raw_bytes: bytes,
        student_id: str,
        assignment_id: str,
        actor_role: Role = "student",
        actor_id: str | None = None,
    ) -> SubmissionFileRecord:
        effective_actor_id = actor_id or student_id
        if actor_role == "student" and effective_actor_id != student_id:
            raise AccessDeniedError("Students can only upload files for their own account.")

        file_id = str(uuid4())
        safe_name = _sanitize_filename(filename)
        storage_path = f"{self.bucket_name}/{assignment_id}/{student_id}/{file_id}_{safe_name}"

        record = SubmissionFileRecord(
            file_id=file_id,
            file_name=Path(filename).name or safe_name,
            file_size=len(raw_bytes),
            file_type=content_type,
            student_id=student_id,
            assignment_id=assignment_id,
            uploaded_at=datetime.now(timezone.utc),
            storage_path=storage_path,
            raw_bytes=raw_bytes,
        )
        self._records[file_id] = record
        return record

    def get_submission_file(
        self,
        *,
        file_id: str,
        actor_id: str,
        actor_role: Role,
    ) -> SubmissionFileRecord:
        record = self._records.get(file_id)
        if record is None:
            raise StoredFileNotFoundError(f"Submission file '{file_id}' was not found.")

        if actor_role == "lecturer":
            return record

        if actor_role == "student" and record.student_id == actor_id:
            return record

        raise AccessDeniedError("Access is restricted to the owning student and the lecturer.")


submission_repository = MockSubmissionRepository()