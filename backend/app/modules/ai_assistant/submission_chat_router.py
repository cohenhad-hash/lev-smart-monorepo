from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import Client

from .submission_chat_schemas import (
    CreateSubmissionChatRequest,
    SendSubmissionChatMessageRequest,
    SendSubmissionChatMessageResponse,
    SubmissionChatResponse,
)
from .submission_chat_service import (
    SubmissionChatAuthError,
    SubmissionChatConfigurationError,
    SubmissionChatForbiddenError,
    SubmissionChatNotFoundError,
    SubmissionChatProviderError,
    create_or_resume_submission_chat,
    get_submission_chat,
    resolve_requester,
    send_submission_chat_message,
)

router = APIRouter(prefix="/api/ai/submission-chats", tags=["AI Submission Chat"])
bearer_auth = HTTPBearer(auto_error=False)


def get_submission_chat_requester(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_auth),
) -> tuple[str, Client | None]:
    token = credentials.credentials if credentials is not None else None
    try:
        return resolve_requester(token)
    except SubmissionChatAuthError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except SubmissionChatConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("", response_model=SubmissionChatResponse)
async def open_submission_chat(
    request: CreateSubmissionChatRequest,
    requester: tuple[str, Client | None] = Depends(get_submission_chat_requester),
):
    student_id, supabase_client = requester
    try:
        return create_or_resume_submission_chat(
            request,
            student_id=student_id,
            supabase_client=supabase_client,
        )
    except SubmissionChatForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SubmissionChatConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/{chat_id}", response_model=SubmissionChatResponse)
async def read_submission_chat(
    chat_id: str,
    requester: tuple[str, Client | None] = Depends(get_submission_chat_requester),
):
    student_id, supabase_client = requester
    try:
        return get_submission_chat(
            chat_id,
            student_id=student_id,
            supabase_client=supabase_client,
        )
    except SubmissionChatNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SubmissionChatForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/{chat_id}/messages", response_model=SendSubmissionChatMessageResponse)
async def post_submission_chat_message(
    chat_id: str,
    request: SendSubmissionChatMessageRequest,
    requester: tuple[str, Client | None] = Depends(get_submission_chat_requester),
):
    student_id, supabase_client = requester
    try:
        return await send_submission_chat_message(
            chat_id,
            message=request.message,
            student_id=student_id,
            supabase_client=supabase_client,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SubmissionChatNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SubmissionChatForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SubmissionChatConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SubmissionChatProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
