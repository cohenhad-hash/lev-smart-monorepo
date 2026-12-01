import os
from google import genai

from .file_processor import process_assignment_file, validate_submission_upload
from .repository import (
    Role,
    SubmissionFileRecord,
    submission_repository,
)
from .schemas import FileMetadataResponse


async def generate_response(message: str) -> str:
    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is not configured")

    client = genai.Client(api_key=api_key)

    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"""
        You are a helpful AI learning assistant.

        Respond in the same language as the user's message.
- If the user writes in Hebrew, respond in natural, fluent Hebrew.
- If the user writes in English, respond in English.
- If the user writes in another language, respond in that language.
- Do not switch languages unless explicitly requested.

        User message:
        {message}
        """
    )

    return response.text or "No response generated."


def _to_metadata_response(record: SubmissionFileRecord) -> FileMetadataResponse:
    return FileMetadataResponse(
        file_id=record.file_id,
        file_name=record.file_name,
        file_size=record.file_size,
        file_type=record.file_type,
        student_id=record.student_id,
        assignment_id=record.assignment_id,
        uploaded_at=record.uploaded_at,
    )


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

    return _to_metadata_response(record)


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
