from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.schemas import (
    RegisteredUser,
    RegistrationRequest,
    RoleAssignmentRequest,
    RoleAssignmentResponse,
)
from app.auth.service import (
    EmailAlreadyRegisteredError,
    UserNotFoundError,
    UserStoreError,
    assign_user_role,
    register_user,
)
from app.modules.auth.schemas import LogoutResponse
from app.modules.auth.security import (
    AuthenticatedContext,
    get_authenticated_context,
    get_current_user,
)
from app.modules.auth.token_revocation import revoke_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/logout", response_model=LogoutResponse)
def logout(
    auth: AuthenticatedContext = Depends(get_authenticated_context),
) -> LogoutResponse:
    revoke_token(auth.access_token, auth.expires_at)
    return LogoutResponse()


@router.post(
    "/register",
    response_model=RegisteredUser,
    status_code=status.HTTP_201_CREATED,
)
def register(registration: RegistrationRequest) -> RegisteredUser:
    try:
        return register_user(registration)
    except EmailAlreadyRegisteredError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from error
    except UserStoreError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User registration is currently unavailable.",
        ) from error


@router.patch(
    "/role",
    response_model=RoleAssignmentResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_role(
    payload: RoleAssignmentRequest,
    current_user: dict[str, object] = Depends(get_current_user),
) -> RoleAssignmentResponse:
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can assign user roles.",
        )

    try:
        return assign_user_role(
            payload.userId,
            payload.role,
            str(current_user["id"]),
        )
    except UserNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        ) from error
    except UserStoreError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Role assignment is currently unavailable.",
        ) from error
