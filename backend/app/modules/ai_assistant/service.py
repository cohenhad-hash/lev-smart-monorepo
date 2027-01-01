import os
from typing import Literal
from google import genai
from pydantic import BaseModel

from .schemas import AiFileValidation, FileMetadataResponse

from .file_processor import process_assignment_file, validate_submission_upload
from .repository import (
    Role,
    SubmissionFileRecord,
    submission_repository,
)
from .schemas import FileMetadataResponse




def validate_uploaded_file_ai(
    *,
    filename: str,
    content_type: str,
    raw_bytes: bytes,
) -> AiFileValidation:
    try:
        if not raw_bytes or len(raw_bytes) == 0:
            return AiFileValidation(
                status="unreadable_or_empty",
                message="הקובץ הועלה, אך נראה ריק או לא קריא. מומלץ לנסות קובץ אחר.",
            )

        lower_name = (filename or "").lower()
        lower_type = (content_type or "").lower()

        if lower_name.endswith(".pdf") or "pdf" in lower_type:
            if not raw_bytes.startswith(b"%PDF-"):
                return AiFileValidation(
                    status="unreadable_or_empty",
                    message="הקובץ הועלה, אך נראה ריק או לא קריא. מומלץ לנסות קובץ אחר.",
                )
        elif lower_name.endswith(".png") or "png" in lower_type:
            if not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
                return AiFileValidation(
                    status="unreadable_or_empty",
                    message="הקובץ הועלה, אך נראה ריק או לא קריא. מומלץ לנסות קובץ אחר.",
                )
        elif lower_name.endswith((".jpg", ".jpeg")) or "jpeg" in lower_type or "jpg" in lower_type:
            if not raw_bytes.startswith(b"\xff\xd8\xff"):
                return AiFileValidation(
                    status="unreadable_or_empty",
                    message="הקובץ הועלה, אך נראה ריק או לא קריא. מומלץ לנסות קובץ אחר.",
                )

        return AiFileValidation(
            status="valid",
            message="הקובץ תקין וקריא.",
        )
    except Exception:
        return AiFileValidation(
            status="unavailable",
            message="הקובץ הועלה בהצלחה, אך בדיקת ה-AI אינה זמינה כרגע.",
        )


def _to_metadata_response(
    record: SubmissionFileRecord,
    ai_validation: AiFileValidation | None = None,
) -> FileMetadataResponse:
    return FileMetadataResponse(
        file_id=record.file_id,
        file_name=record.file_name,
        file_size=record.file_size,
        file_type=record.file_type,
        student_id=record.student_id,
        assignment_id=record.assignment_id,
        uploaded_at=record.uploaded_at,
        ai_validation=ai_validation,
    )

async def generate_response(message: str) -> str:
    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is not configured")

    client = genai.Client(api_key=api_key)

    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"""
        You are a helpful AI learning assistant.

        Student message:
        {message}
        """,
    )

    return response.text or ""


def store_submission_file(
    *,
    filename: str,
    content: bytes,
    student_id: str,
    assignment_id: str,
    actor_id: str,
    actor_role: Role,
    scheme: str = "https",
    host: str = "localhost",
    x_forwarded_proto: str | None = "https",
) -> FileMetadataResponse:
    processed = validate_submission_upload(
        filename=filename,
        content=content,
        scheme=scheme,
        host=host,
        x_forwarded_proto=x_forwarded_proto,
    )

    record = submission_repository.save_submission_file(
        filename=processed.filename,
        content_type=processed.mime_type,
        raw_bytes=processed.raw_bytes,
        student_id=student_id,
        assignment_id=assignment_id,
        actor_role=actor_role,
        actor_id=actor_id,
    )

    ai_validation = validate_uploaded_file_ai(
        filename=processed.filename,
        content_type=processed.mime_type,
        raw_bytes=processed.raw_bytes,
    )

    return _to_metadata_response(record, ai_validation=ai_validation)


def retrieve_submission_metadata(
    *,
    file_id: str,
    actor_id: str,
    actor_role: Role,
) -> FileMetadataResponse:
    record = submission_repository.get_submission_file(
        file_id=file_id,
        actor_id=actor_id,
        actor_role=actor_role,
    )
    return _to_metadata_response(record)