import json

from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile

from .schemas import (
    ChatRequest,
    ChatResponse,
    EvaluationCriteria,
    EvaluationResponse,
    FileMetadataResponse,
)
from .service import (
    generate_response,
    retrieve_submission_metadata,
    store_submission_file,
)
from .file_processor import (
    FileProcessingError,
    FileSizeExceededError,
    InsecureTransportError,
    process_assignment_file,
)
from .evaluation_service import (
    evaluate_assignment,
    EvaluationConfigurationError,
    EvaluationProviderError,
)
from .repository import (
    AccessDeniedError,
    Role,
    StoredFileNotFoundError,
)
from .submission_chat_repository import submission_context_cache

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


def _resolve_mock_actor(
    x_user_id: str | None,
    x_user_role: str | None,
    fallback_student_id: str | None = None,
) -> tuple[str, Role]:
    role_raw = (x_user_role or "student").strip().lower()
    if role_raw not in ("student", "lecturer"):
        raise HTTPException(
            status_code=400,
            detail="Invalid X-User-Role header. Expected 'student' or 'lecturer'.",
        )
    role: Role = role_raw  # type: ignore[assignment]
    actor_id = (x_user_id or fallback_student_id or "").strip()
    if not actor_id:
        raise HTTPException(
            status_code=400,
            detail="Missing actor identifier (provide X-User-Id or student_id).",
        )
    return actor_id, role


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        reply = await generate_response(request.message)
        return ChatResponse(reply=reply)
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="AI service request failed")


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate(
    file: UploadFile = File(...),
    assignment_description: str = Form(...),
    criteria_json: str = Form(...),
    submission_id: str | None = Form(None),
):
    try:
        content = await file.read()
        assignment = process_assignment_file(file.filename or "", content)

        criteria_data = json.loads(criteria_json)
        criteria = [EvaluationCriteria(**item) for item in criteria_data]

        result = await evaluate_assignment(
            assignment=assignment,
            assignment_description=assignment_description,
            criteria=criteria,
            submission_id=submission_id,
        )
        submission_context_cache.save(
            result.submission_id,
            filename=assignment.filename,
            extracted_text=assignment.extracted_text,
        )
        return result

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid criteria JSON")
    except FileProcessingError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except EvaluationConfigurationError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except EvaluationProviderError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="AI evaluation failed")


@router.post(
    "/submissions/upload",
    response_model=FileMetadataResponse,
    status_code=201,
)
async def upload_submission(
    request: Request,
    file: UploadFile = File(...),
    student_id: str = Form(...),
    assignment_id: str = Form(...),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
    x_forwarded_proto: str | None = Header(default=None, alias="X-Forwarded-Proto"),
):
    actor_id, actor_role = _resolve_mock_actor(
        x_user_id=x_user_id,
        x_user_role=x_user_role,
        fallback_student_id=student_id,
    )
    try:
        content = await file.read()
        return store_submission_file(
            filename=file.filename or "",
            content=content,
            student_id=student_id.strip(),
            assignment_id=assignment_id.strip(),
            actor_id=actor_id,
            actor_role=actor_role,
            scheme=request.url.scheme,
            host=request.url.hostname or "",
            x_forwarded_proto=x_forwarded_proto,
        )
    except InsecureTransportError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileSizeExceededError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except FileProcessingError as e:
        raise HTTPException(status_code=415, detail=str(e))
    except AccessDeniedError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to store submission file.")


@router.get(
    "/submissions/{file_id}",
    response_model=FileMetadataResponse,
)
async def get_submission(
    file_id: str,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
):
    actor_id, actor_role = _resolve_mock_actor(
        x_user_id=x_user_id,
        x_user_role=x_user_role,
    )
    try:
        return retrieve_submission_metadata(
            file_id=file_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
    except StoredFileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AccessDeniedError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to retrieve submission file.")
