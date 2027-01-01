from collections.abc import Callable
from contextlib import contextmanager
from urllib.parse import quote
from uuid import UUID
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from httpx import RequestError
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError
from starlette.concurrency import run_in_threadpool

from .material_storage import InvalidObject, StorageUnavailable, private_file
from .materials import MaterialMissing, NotEnrolled, student_materials

from .repository import (
    CourseFolderNotFoundError,
    CourseMaterialPermissionError,
    CourseStoreError,
    CourseStoreNotConfigured,
)
from .schemas import (
    Course,
    CourseCreateRequest,
    CourseDetails,
    CourseDraftCreateRequest,
    CourseListResponse,
    CourseMaterialResponse,
    CourseResponse,
    CourseStatusUpdateRequest,
    CourseSummary,
    EnrollmentByEmail,
    StudentCourse,
    CourseTopic,
    EnrollStudentRequest,
    TopicCreate,
    UpdateCourseRequest,
    CourseMaterial,
    AssignmentResponse,
    MaterialSummary,
)
from .service import (
    get_authenticated_client,
    CourseNotEditableError,
    CoursePersistenceNotConfigured,
    EnrollmentAuthenticationError,
    EnrollmentConfigurationError,
    EnrollmentPermissionError,
    InvalidCourseMaterialError,
    CourseUnavailableError,
    InvalidCourseStatus,
    MAX_COURSE_MATERIAL_SIZE_BYTES,
    create_topic,
    create_course,
    enroll_student_with_token,
    get_courses_for_user,
    get_editable_course,
    get_my_courses,
    get_teaching_courses,
    get_topics,
    list_courses,
    save_course,
    StudentAlreadyEnrolledError,
    StudentNotFoundError,
    update_course_status,
    update_editable_course,
    update_material,
    delete_material,
    MaterialUnavailableError,
    upload_course_material,
    create_assignment,
    get_assignments,
)

router = APIRouter(prefix="/api/courses", tags=["Courses"])
bearer_auth = HTTPBearer(auto_error=False)


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_access_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_auth),
) -> str:
    if credentials is None:
        raise unauthorized("יש להתחבר כדי להמשיך.")
    return credentials.credentials


@contextmanager
def handle_course_errors(failure_detail: str):
    try:
        yield
    except EnrollmentAuthenticationError as exc:
        raise unauthorized("יש להתחבר מחדש.") from exc
    except AuthApiError as exc:
        if exc.status in (400, 401, 403):
            raise unauthorized("יש להתחבר מחדש.") from exc
        raise HTTPException(
            status_code=502, detail="שירות ההתחברות אינו זמין."
        ) from exc
    except EnrollmentConfigurationError as exc:
        raise HTTPException(
            status_code=503, detail="שירות הקורסים אינו מוגדר."
        ) from exc
    except (CourseNotEditableError, CourseUnavailableError, StudentNotFoundError, MaterialUnavailableError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except EnrollmentPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except StudentAlreadyEnrolledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except APIError as exc:
        if exc.code == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="אין הרשאה לבצע את הפעולה.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=failure_detail,
        ) from exc
    except RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=failure_detail,
        ) from exc


@router.get(
    "",
    response_model=CourseListResponse | list[CourseResponse],
)
def list_courses_route(request: Request, user_id: UUID | None = None):
    if user_id is None:
        return list_courses()

    load = getattr(request.app.state, "course_list_callback", None)
    try:
        viewer, courses = get_courses_for_user(user_id=user_id, load=load)
        return CourseListResponse(user=viewer, courses=courses)
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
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


@router.post(
    "",
    response_model=Course | CourseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_course_route(
    request_data: CourseDraftCreateRequest | CourseCreateRequest,
    request: Request,
):
    if isinstance(request_data, CourseCreateRequest):
        return create_course(request_data)

    persist: Callable[[Course], Course] | None = getattr(
        request.app.state, "course_draft_persist_callback", None
    )
    course_data = request_data.model_dump(exclude={"user_id"})
    try:
        return save_course(
            course_data=course_data,
            saving_user_id=request_data.user_id,
            persist=persist,
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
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
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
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


@router.post("/{course_id}/enrollments", status_code=status.HTTP_204_NO_CONTENT)
def enroll_student_route(
    course_id: UUID,
    request: EnrollStudentRequest | EnrollmentByEmail,
    access_token: str = Depends(require_access_token),
) -> Response:
    with handle_course_errors("שמירת השיוך נכשלה."):
        identifier = request.email if isinstance(request, EnrollmentByEmail) else request.user_id
        enroll_student_with_token(access_token, course_id, identifier)

    return Response(status_code=204)


@router.get("/teaching", response_model=list[CourseSummary])
def teaching_courses_route(access_token: str = Depends(require_access_token)):
    with handle_course_errors("לא ניתן לטעון את הקורסים להוראה."):
        return get_teaching_courses(access_token)


@router.get("/mine", response_model=list[StudentCourse])
def my_courses_route(access_token: str = Depends(require_access_token)):
    with handle_course_errors("לא ניתן לטעון את הקורסים כרגע."):
        return get_my_courses(access_token)


@router.get("/{course_id}/edit", response_model=CourseDetails)
def get_course_for_edit_route(
    course_id: UUID,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("לא ניתן לטעון את פרטי הקורס כרגע."):
        return get_editable_course(access_token, course_id)


@router.put("/{course_id}/edit", response_model=CourseDetails)
def update_course_route(
    course_id: UUID,
    request_data: UpdateCourseRequest,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("שמירת פרטי הקורס נכשלה."):
        return update_editable_course(access_token, course_id, request_data)


@router.post(
    "/{course_id}/materials",
    response_model=CourseMaterialResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_course_material_route(
    course_id: UUID,
    file: UploadFile = File(...),
    title: str = Form(...),
    folder_id: UUID | None = Form(None),
    access_token: str = Depends(require_access_token),
):
    content = await file.read(MAX_COURSE_MATERIAL_SIZE_BYTES + 1)
    if len(content) > MAX_COURSE_MATERIAL_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="גודל הקובץ חורג מהמגבלה של 25MB.",
        )

    try:
        with handle_course_errors("העלאת חומר הלימוד נכשלה."):
            return await run_in_threadpool(
                upload_course_material,
                access_token,
                course_id,
                folder_id,
                title,
                file.filename,
                file.content_type,
                content,
            )
    except InvalidCourseMaterialError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except CourseFolderNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except CourseMaterialPermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    except CourseStoreNotConfigured as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="שירות אחסון הקורסים אינו מוגדר.",
        ) from error
    except CourseStoreError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="שמירת חומר הלימוד נכשלה.",
        ) from error

@router.post(
    "/{course_id}/assignments",
    response_model=AssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_assignment_route(
    course_id: UUID,
    title: str = Form(...),
    due_date: datetime = Form(...),
    description: str | None = Form(None),
    file: UploadFile | None = File(None),
    access_token: str = Depends(require_access_token),
):
    attachment = None
    if file is not None:
        content = await file.read(MAX_COURSE_MATERIAL_SIZE_BYTES + 1)
        if len(content) > MAX_COURSE_MATERIAL_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="גודל הקובץ חורג מהמגבלה של 25MB.",
            )
        attachment = (content, file.content_type, file.filename)

    try:
        with handle_course_errors("יצירת המטלה נכשלה."):
            return await run_in_threadpool(
                create_assignment,
                access_token,
                course_id,
                title,
                description,
                due_date,
                attachment,
            )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get(
    "/{course_id}/assignments",
    response_model=list[AssignmentResponse],
    status_code=status.HTTP_200_OK,
)
def list_assignments_route(
    course_id: UUID,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("לא ניתן לטעון את המטלות."):
        return get_assignments(access_token, course_id)



@router.post("/{course_id}/topics", response_model=CourseTopic, status_code=201)
def create_topic_route(
    course_id: UUID,
    request: TopicCreate,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("שמירת הנושא נכשלה."):
        return create_topic(access_token, course_id, request)


@router.get("/{course_id}/topics", response_model=list[CourseTopic])
def get_topics_route(
    course_id: UUID,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("לא ניתן לטעון את הנושאים."):
        return get_topics(access_token, course_id)


@router.put("/{course_id}/materials/{material_id}", response_model=CourseMaterial)
def update_material_route(
    course_id: UUID,
    material_id: UUID,
    title: str | None = Form(default=None),
    description: str | None = Form(default=None),
    topic_id: UUID | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("עדכון החומר נכשל."):
        new_file = None
        if file is not None:
            content = file.file.read()
            new_file = (content, getattr(file, "content_type", None), file.filename or "file")
        partial = {
            "title": title,
            "description": description,
            "topic_id": str(topic_id) if topic_id else None,
        }
        updated = update_material(access_token, course_id, material_id, partial, new_file)
        return updated


@router.delete("/{course_id}/materials/{material_id}", status_code=204)
def delete_material_route(
    course_id: UUID,
    material_id: UUID,
    access_token: str = Depends(require_access_token),
) -> Response:
    with handle_course_errors("מחיקת החומר נכשלה."):
        delete_material(access_token, course_id, material_id)
        return Response(status_code=204)


def load_materials(token: str, course_id: UUID, material_id: UUID | None = None, *, file_only=False, folders=False):
    with handle_course_errors("Could not load course materials."):
        client, user_id = get_authenticated_client(token)
        try:
            return student_materials(client, user_id, course_id, material_id, file_only=file_only, folders=folders)
        except NotEnrolled as exc:
            raise HTTPException(403, "Access to this course is restricted.") from exc
        except MaterialMissing as exc:
            raise HTTPException(404, "Material not found.") from exc


@router.get("/{course_id}/materials", response_model=list[MaterialSummary])
def materials_route(course_id: UUID, token: str = Depends(require_access_token)):
    return load_materials(token, course_id)


@router.get("/{course_id}/materials/folders", response_model=list[CourseTopic])
def folders_route(course_id: UUID, token: str = Depends(require_access_token)):
    return load_materials(token, course_id, folders=True)


@router.get("/{course_id}/materials/{material_id}", response_model=MaterialSummary)
def material_route(course_id: UUID, material_id: UUID, token: str = Depends(require_access_token)):
    return load_materials(token, course_id, material_id)


@router.get("/{course_id}/materials/{material_id}/file", response_class=Response)
def material_file(course_id: UUID, material_id: UUID, download: bool = False,
                  token: str = Depends(require_access_token)):
    row = load_materials(token, course_id, material_id, file_only=True)
    try:
        name, mime, data = private_file(row, course_id, token)
    except InvalidObject as exc:
        raise HTTPException(404, "Material not found.") from exc
    except (StorageUnavailable, RequestError) as exc:
        raise HTTPException(503, "Storage unavailable.") from exc
    if not download and not mime:
        raise HTTPException(415, "Download this file to open it.")
    mode = "attachment" if download else "inline"
    return Response(data, media_type=mime or "application/octet-stream", headers={
        "Content-Disposition": f"{mode}; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "sandbox; default-src 'none'",
    })
