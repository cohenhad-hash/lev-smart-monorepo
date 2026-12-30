import asyncio
import os
from uuid import UUID

import jwt
from google import genai
from google.genai import types
from supabase import Client, create_client

from app.modules.auth.token_revocation import is_token_revoked

from .submission_chat_prompts import build_submission_chat_prompt
from .submission_chat_repository import (
    StoredMessage,
    StoredSubmissionChat,
    SupabaseSubmissionChatRepository,
    submission_chat_store,
    submission_context_cache,
)
from .submission_chat_schemas import (
    CreateSubmissionChatRequest,
    SendSubmissionChatMessageResponse,
    SubmissionChatContext,
    SubmissionChatMessageResponse,
    SubmissionChatResponse,
)

LOCAL_DEV_STUDENT_ID = "local-dev-student"


class SubmissionChatAuthError(RuntimeError):
    pass


class SubmissionChatForbiddenError(RuntimeError):
    pass


class SubmissionChatNotFoundError(RuntimeError):
    pass


class SubmissionChatConfigurationError(RuntimeError):
    pass


class SubmissionChatProviderError(RuntimeError):
    pass


def _is_truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _try_verify_team1_jwt(access_token: str) -> str | None:
    """Verify a Team 1 HS256 JWT issued by /api/auth/login when JWT_SECRET is configured."""
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32:
        return None
    try:
        payload = jwt.decode(access_token, secret, algorithms=["HS256"])
        sub = payload.get("sub")
        if isinstance(sub, str):
            UUID(sub)
            if is_token_revoked(access_token):
                raise SubmissionChatAuthError("Authentication is required.")
            return sub
    except (jwt.InvalidTokenError, ValueError):
        return None
    return None


def resolve_requester(access_token: str | None) -> tuple[str, Client | None]:
    """Resolve the current student identity from a Team 1 or Supabase Bearer token (Task 252).

    - Accepts Team 1 HS256 JWTs (from /api/auth/login, stored as lev_smart_access_token)
      as well as Supabase Auth JWTs (for Supabase RLS persistence).
    - When AI_CHAT_REQUIRE_AUTH=true or a Bearer token is provided, invalid/missing tokens
      raise 401 Unauthorized.
    """
    require_auth = _is_truthy(os.getenv("AI_CHAT_REQUIRE_AUTH"))

    if not access_token:
        if require_auth:
            raise SubmissionChatAuthError("יש להתחבר כדי לפתוח צ'אט על העבודה.")
        return LOCAL_DEV_STUDENT_ID, None

    team1_user_id = _try_verify_team1_jwt(access_token)
    if team1_user_id is not None:
        return team1_user_id, None

    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_ANON_KEY")
    if not supabase_url or not supabase_key:
        if len(os.getenv("JWT_SECRET", "")) >= 32:
            raise SubmissionChatAuthError("יש להתחבר מחדש.")
        raise SubmissionChatConfigurationError("Supabase configuration is missing.")

    try:
        client = create_client(supabase_url, supabase_key)
        response = client.auth.get_user(access_token)
    except Exception as exc:
        raise SubmissionChatAuthError("יש להתחבר מחדש.") from exc

    if response is None or response.user is None:
        raise SubmissionChatAuthError("יש להתחבר מחדש.")

    client.postgrest.auth(access_token)
    return str(response.user.id), client


def _use_supabase_persistence(client: Client | None) -> bool:
    return client is not None and _is_truthy(os.getenv("AI_CHAT_USE_SUPABASE"))


def _to_message_response(msg: StoredMessage) -> SubmissionChatMessageResponse:
    return SubmissionChatMessageResponse(
        id=msg.id,
        role=msg.role,
        content=msg.content,
        created_at=msg.created_at,
    )


def _to_chat_response(chat: StoredSubmissionChat) -> SubmissionChatResponse:
    return SubmissionChatResponse(
        chat_id=chat.chat_id,
        submission_id=chat.submission_id,
        created_at=chat.created_at,
        messages=[_to_message_response(msg) for msg in chat.messages],
        has_submission_text=bool(
            chat.context.submission_text and chat.context.submission_text.strip()
        ),
    )


def _enrich_context(submission_id: str, context: SubmissionChatContext) -> SubmissionChatContext:
    cached = submission_context_cache.get(submission_id)
    if not cached:
        return context
    return context.model_copy(
        update={
            "submission_filename": context.submission_filename or cached.get("filename"),
            "submission_text": context.submission_text or cached.get("extracted_text"),
        }
    )


def create_or_resume_submission_chat(
    request: CreateSubmissionChatRequest,
    *,
    student_id: str,
    supabase_client: Client | None = None,
) -> SubmissionChatResponse:
    enriched_context = _enrich_context(request.submission_id, request.context)

    if _use_supabase_persistence(supabase_client):
        repo = SupabaseSubmissionChatRepository(supabase_client)
        chat = repo.create_or_update_chat(
            submission_id=request.submission_id,
            student_id=student_id,
            context=enriched_context,
        )
        return _to_chat_response(chat)

    owner_id = submission_chat_store.get_submission_owner(request.submission_id)
    if owner_id is not None and owner_id != student_id:
        raise SubmissionChatForbiddenError("אין לך הרשאה לגשת לצ'אט של עבודה אחרת.")

    chat = submission_chat_store.create_or_update_chat(
        submission_id=request.submission_id,
        student_id=student_id,
        context=enriched_context,
    )
    return _to_chat_response(chat)


def get_submission_chat(
    chat_id: str,
    *,
    student_id: str,
    supabase_client: Client | None = None,
) -> SubmissionChatResponse:
    chat = _load_owned_chat(chat_id, student_id=student_id, supabase_client=supabase_client)
    return _to_chat_response(chat)


def _load_owned_chat(
    chat_id: str,
    *,
    student_id: str,
    supabase_client: Client | None = None,
) -> StoredSubmissionChat:
    if _use_supabase_persistence(supabase_client):
        repo = SupabaseSubmissionChatRepository(supabase_client)
        chat = repo.get_chat(chat_id)
    else:
        chat = submission_chat_store.get_chat(chat_id)

    if chat is None:
        raise SubmissionChatNotFoundError("השיחה המבוקשת לא נמצאה.")

    if chat.student_id != student_id:
        raise SubmissionChatForbiddenError("אין לך הרשאה לגשת לשיחה של סטודנטית אחרת.")

    return chat


async def send_submission_chat_message(
    chat_id: str,
    *,
    message: str,
    student_id: str,
    supabase_client: Client | None = None,
) -> SendSubmissionChatMessageResponse:
    cleaned_message = message.strip()
    if not cleaned_message:
        raise ValueError("יש להקליד הודעה לפני השליחה.")

    chat = _load_owned_chat(chat_id, student_id=student_id, supabase_client=supabase_client)

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise SubmissionChatConfigurationError("GOOGLE_API_KEY is not configured.")

    model = os.getenv("GEMINI_CHAT_MODEL", "gemini-flash-lite-latest")
    timeout = float(os.getenv("AI_CHAT_TIMEOUT_SECONDS", "30"))

    history = [{"role": item.role, "content": item.content} for item in chat.messages]
    prompt = build_submission_chat_prompt(
        context=chat.context,
        history=history,
        user_message=cleaned_message,
    )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    try:
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=prompt,
            ),
            timeout=timeout,
        )
    except asyncio.TimeoutError as exc:
        print(f"Gemini submission chat timeout: {type(exc).__name__}: {exc}")
        raise SubmissionChatProviderError(
            f"התשובה מה־AI חרגה ממגבלת הזמן ({timeout:g} שניות)."
        ) from exc
    except Exception as exc:
        print(f"Gemini submission chat error: {type(exc).__name__}: {exc}")
        raise SubmissionChatProviderError("לא הצלחנו לקבל תשובה מה־AI כרגע.") from exc

    reply_text = (getattr(response, "text", None) or "").strip()
    if not reply_text:
        raise SubmissionChatProviderError("התקבלה תשובה ריקה משירות ה־AI.")

    if _use_supabase_persistence(supabase_client):
        repo = SupabaseSubmissionChatRepository(supabase_client)
        user_msg = repo.append_message(
            chat_id=chat.chat_id,
            student_id=student_id,
            role="user",
            content=cleaned_message,
        )
        assistant_msg = repo.append_message(
            chat_id=chat.chat_id,
            student_id=student_id,
            role="assistant",
            content=reply_text,
        )
    else:
        user_msg = submission_chat_store.append_message(
            chat_id=chat.chat_id, role="user", content=cleaned_message
        )
        assistant_msg = submission_chat_store.append_message(
            chat_id=chat.chat_id, role="assistant", content=reply_text
        )

    return SendSubmissionChatMessageResponse(
        chat_id=chat.chat_id,
        user_message=_to_message_response(user_msg),
        assistant_message=_to_message_response(assistant_msg),
    )
