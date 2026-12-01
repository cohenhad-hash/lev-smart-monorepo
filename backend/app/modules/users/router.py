from fastapi import APIRouter, HTTPException, status

from .repository import (
    UserNotFoundError,
    UserProviderRequestError,
    UserProviderUnavailableError,
)
from .schemas import RoleUpdateRequest, UserResponse
from .service import assign_user_role


router = APIRouter(prefix="/api/users", tags=["Users"])


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "User not found"},
        status.HTTP_502_BAD_GATEWAY: {"description": "Supabase request failed"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Supabase credentials are not configured"
        },
    },
)
async def update_user_role(
    user_id: str,
    request: RoleUpdateRequest,
) -> UserResponse:
    try:
        return await assign_user_role(user_id, request.role)
    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from None
    except UserProviderRequestError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="User service request failed",
        ) from None
    except UserProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User service is unavailable",
        ) from None
