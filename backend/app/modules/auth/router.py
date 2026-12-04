from fastapi import APIRouter, HTTPException, status

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    InvalidCredentialsError,
)
from app.modules.auth.schemas import LoginRequest, LoginResponse
from app.modules.auth.service import authenticate_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Invalid email or password"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Authentication service unavailable"
        },
    },
)
async def login(request: LoginRequest) -> LoginResponse:
    try:
        user = await authenticate_user(request.email, request.password)
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        ) from None
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable",
        ) from None

    return LoginResponse(user=user)
