from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.modules.courses.router import require_access_token, handle_course_errors
from .service import get_my_submission, submit_file, SubmissionConflict, SubmissionStoreUnavailable
from .validation import MAX_SUBMISSION_BYTES, InvalidSubmission, SubmissionTooLarge, SubmissionForbidden

router = APIRouter(prefix="/api/courses", tags=["Submissions"])


class SubmissionReceipt(BaseModel):
    id: UUID
    course_id: UUID
    assignment_id: UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    submitted_at: datetime


@router.get("/{course_id}/assignments/{assignment_id}/submissions/mine",
            response_model=SubmissionReceipt | None)
def read_own_submission(course_id: UUID, assignment_id: UUID, token: str = Depends(require_access_token)):
    try:
        with handle_course_errors("קריאת ההגשה נכשלה."):
            return get_my_submission(token, course_id, assignment_id)
    except SubmissionForbidden as exc:
        raise HTTPException(403, "אין הרשאה למטלה זו.") from exc


@router.post("/{course_id}/assignments/{assignment_id}/submissions", status_code=201,
             response_model=SubmissionReceipt)
async def create_submission(course_id: UUID, assignment_id: UUID, file: UploadFile = File(...),
                            token: str = Depends(require_access_token)):
    try:
        payload = await file.read(MAX_SUBMISSION_BYTES + 1)
        if len(payload) > MAX_SUBMISSION_BYTES:
            raise SubmissionTooLarge("File exceeds 10MB.")
        with handle_course_errors("שמירת ההגשה נכשלה."):
            return await run_in_threadpool(submit_file, token, course_id, assignment_id,
                                           file.filename, file.content_type, payload)
    except SubmissionTooLarge as exc:
        raise HTTPException(413, "גודל הקובץ המרבי הוא 10MB.") from exc
    except InvalidSubmission as exc:
        raise HTTPException(400, "הקובץ אינו תקין או אינו נתמך.") from exc
    except SubmissionForbidden as exc:
        raise HTTPException(403, "אין הרשאה למטלה זו.") from exc
    except SubmissionConflict as exc:
        raise HTTPException(409, "כבר קיימת הגשה למטלה זו.") from exc
    except SubmissionStoreUnavailable as exc:
        raise HTTPException(503, "לא התקבל אישור שמירה. בדקו את מצב ההגשה לפני ניסיון נוסף.") from exc
    finally:
        await file.close()
