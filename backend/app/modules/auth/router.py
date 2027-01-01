from fastapi import APIRouter, HTTPException, status

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    InvalidCredentialsError,
)
from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    Verify2FARequest,
)
from app.modules.auth.security import create_access_token
from app.modules.auth.service import authenticate_user, verify_two_factor_code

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
        user, requires_2fa = await authenticate_user(request.email, request.password)
        access_token = (
            None
            if requires_2fa
            else create_access_token(user.id, mfa_verified=False)
        )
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

    if requires_2fa:
        return LoginResponse(
            user=user,
            requiresTwoFactor=True,
            message="2FA verification code generated and logged",
        )

    return LoginResponse(
        user=user,
        requiresTwoFactor=False,
        accessToken=access_token,
    )


@router.post(
    "/2fa/verify",
    response_model=LoginResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Invalid or expired 2FA code"},
    },
)
async def verify_2fa(request: Verify2FARequest) -> LoginResponse:
    try:
        user = verify_two_factor_code(request.email, request.code)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from None
    try:
        access_token = create_access_token(user.id, mfa_verified=True)
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable",
        ) from None

    return LoginResponse(
        user=user,
        requiresTwoFactor=False,
        message="2FA verified successfully",
        accessToken=access_token,
    )
