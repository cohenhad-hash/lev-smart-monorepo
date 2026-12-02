from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from .schemas import Course, CourseStatusUpdateRequest
from .repository import CourseStoreError, CourseStoreNotConfigured
from .service import (
    CoursePersistenceNotConfigured,
    InvalidCourseStatus,
    update_course_status,
)

router = APIRouter(prefix="/api/courses", tags=["Courses"])


@router.patch("/{course_id}/status", response_model=Course)
def change_course_status(
    course_id: UUID,
    request_data: CourseStatusUpdateRequest,
    request: Request,
):
    persist: Callable[[Course], Course] | None = getattr(
        request.app.state, "course_status_persist_callback", None
    )
    load = getattr(request.app.state, "course_status_load_callback", None)
    try:
        return update_course_status(
            course_id=course_id,
            user_id=request_data.user_id,
            status=request_data.status,
            persist=persist,
            load=load,
        )
    except InvalidCourseStatus as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except CoursePersistenceNotConfigured as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except CourseStoreNotConfigured as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except CourseStoreError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Course storage returned an invalid result",
        ) from error
