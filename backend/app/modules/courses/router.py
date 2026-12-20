from contextlib import contextmanager
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status, UploadFile, File, Form
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from httpx import RequestError
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError

from .schemas import (
    CourseCreateRequest,
    CourseDetails,
    CourseResponse,
    CourseSummary,
    CourseTopic,
    TopicCreate,
    EnrollmentByEmail,
    StudentCourse,
    EnrollStudentRequest,
    UpdateCourseRequest,
    CourseMaterial,
)
from .service import (
    CourseNotEditableError,
    CourseUnavailableError,
    create_topic,
    get_topics,
    EnrollmentAuthenticationError,
    EnrollmentConfigurationError,
    EnrollmentPermissionError,
    StudentNotFoundError,
    get_teaching_courses,
    StudentAlreadyEnrolledError,
    create_course,
    enroll_student_with_token,
    get_editable_course,
    get_my_courses,
    list_courses,
    update_editable_course,
    update_material,
    delete_material,
    MaterialUnavailableError,
)

router = APIRouter(prefix="/api/courses", tags=["Courses"])
bearer_auth = HTTPBearer(auto_error=False)


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401,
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
                status_code=403, detail="אין הרשאה לבצע את הפעולה."
            ) from exc
        raise HTTPException(status_code=502, detail=failure_detail) from exc
    except RequestError as exc:
        raise HTTPException(status_code=502, detail=failure_detail) from exc


@router.post("/{course_id}/enrollments", status_code=204)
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
    request: UpdateCourseRequest,
    access_token: str = Depends(require_access_token),
):
    with handle_course_errors("שמירת פרטי הקורס נכשלה."):
        return update_editable_course(access_token, course_id, request)


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def create_course_route(payload: CourseCreateRequest):
    return create_course(payload)


@router.get("", response_model=list[CourseResponse])
def list_courses_route():
    return list_courses()


@router.post("/{course_id}/topics", response_model=CourseTopic, status_code=201)
def create_topic_route(
    course_id: UUID, request: TopicCreate, token: str = Depends(require_access_token)
):
    with handle_course_errors("שמירת הנושא נכשלה."):
        return create_topic(token, course_id, request)


@router.get("/{course_id}/topics", response_model=list[CourseTopic])
def topics_route(course_id: UUID, token: str = Depends(require_access_token)):
    with handle_course_errors("טעינת הנושאים נכשלה."):
        return get_topics(token, course_id)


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
        partial = {"title": title, "description": description, "topic_id": str(topic_id) if topic_id else None}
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
