from fastapi import APIRouter, Depends, HTTPException

from app.modules.auth.security import get_current_user

from .feedback_repository import FeedbackStorageError, get_feedback_client, load_feedback
from .feedback_schemas import StructuredFeedback
from .repository import AccessDeniedError, StoredFileNotFoundError, submission_repository

router = APIRouter(prefix="/api/ai", tags=["AI Structured Feedback"])


def check_submission_access(file_id: str, user: dict) -> None:
    role = user.get("role")
    if role not in ("student", "lecturer"):
        raise HTTPException(status_code=403, detail="Access denied.")
    try:
        submission_repository.get_submission_file(
            file_id=file_id,
            actor_id=str(user["id"]),
            actor_role=role,
        )
    except StoredFileNotFoundError:
        raise HTTPException(status_code=404, detail="Submission not found.")
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="Access denied.")


@router.get("/submissions/{file_id}/feedback", response_model=StructuredFeedback)
async def get_submission_feedback(
    file_id: str,
    user: dict = Depends(get_current_user),
):
    check_submission_access(file_id, user)

    try:
        feedback = load_feedback(get_feedback_client(), file_id)
    except FeedbackStorageError as e:
        raise HTTPException(status_code=503, detail=str(e))

    if feedback is None:
        raise HTTPException(status_code=404, detail="No feedback yet for this submission.")
    return feedback