from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from .schemas import (
    Course,
    CourseDraftCreateRequest,
    CourseListResponse,
    CourseStatusUpdateRequest,
)
from .repository import CourseStoreError, CourseStoreNotConfigured
from .service import (
    CoursePersistenceNotConfigured,
    InvalidCourseStatus,
    get_courses_for_user,
    save_course,
    update_course_status,
)

router = APIRouter(prefix="/api/courses", tags=["Courses"])


@router.get("", response_model=CourseListResponse)
def list_courses(user_id: UUID, request: Request):
    load = getattr(request.app.state, "course_list_callback", None)
    try:
        viewer, courses = get_courses_for_user(user_id=user_id, load=load)
        return CourseListResponse(user=viewer, courses=courses)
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


@router.post("", response_model=Course, status_code=status.HTTP_201_CREATED)
def create_course_draft(request_data: CourseDraftCreateRequest, request: Request):
    persist = getattr(request.app.state, "course_draft_persist_callback", None)
    course_data = request_data.model_dump(exclude={"user_id"})
    try:
        return save_course(
            course_data=course_data,
            saving_user_id=request_data.user_id,
            persist=persist,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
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
