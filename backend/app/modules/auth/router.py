from fastapi import APIRouter, Depends, HTTPException, status

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    InvalidCredentialsError,
)
from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    ProfileEmailRequest,
    ProfileEmailVerifyRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    Verify2FARequest,
)
from app.modules.auth.security import create_access_token, get_current_user
from app.modules.auth.service import (
    CurrentEmailUnchangedError,
    DuplicateProfileEmailError,
    ExpiredProfileEmailOtpError,
    InvalidProfileEmailOtpError,
    ProfileNotFoundError,
    authenticate_user,
    get_user_profile,
    request_profile_email_change,
    update_user_profile,
    verify_profile_email_change,
    verify_two_factor_code,
)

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
        access_token = None if requires_2fa else create_access_token(user.id)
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
        access_token = create_access_token(user.id)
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


@router.get(
    "/profile",
    response_model=ProfileResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Authentication required or token invalid"
        },
        status.HTTP_404_NOT_FOUND: {"description": "User profile not found"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Authentication service unavailable"
        },
    },
)
async def get_profile(
    current_user: dict[str, object] = Depends(get_current_user),
) -> ProfileResponse:
    try:
        profile = await get_user_profile(str(current_user["id"]))
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from None

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        )

    return ProfileResponse.model_validate(profile)


@router.patch(
    "/profile",
    response_model=ProfileResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Authentication required or token invalid"
        },
        status.HTTP_404_NOT_FOUND: {"description": "User profile not found"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Authentication service unavailable"
        },
    },
)
async def update_profile(
    request: ProfileUpdateRequest,
    current_user: dict[str, object] = Depends(get_current_user),
) -> ProfileResponse:
    try:
        profile = await update_user_profile(
            str(current_user["id"]), request.fullName
        )
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from None

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        )

    return ProfileResponse.model_validate(profile)


@router.post(
    "/profile/email/request",
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Email is already current"},
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Authentication required or token invalid"
        },
        status.HTTP_404_NOT_FOUND: {"description": "User profile not found"},
        status.HTTP_409_CONFLICT: {"description": "Email is already in use"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Authentication service unavailable"
        },
    },
)
async def request_profile_email_update(
    request: ProfileEmailRequest,
    current_user: dict[str, object] = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await request_profile_email_change(
            str(current_user["id"]), str(request.newEmail)
        )
    except CurrentEmailUnchangedError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The new email matches the current email.",
        ) from None
    except DuplicateProfileEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        ) from None
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from None

    return {"message": "Verification code generated and logged."}


@router.post(
    "/profile/email/verify",
    response_model=ProfileResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Verification code expired"},
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Authentication required or verification code invalid"
        },
        status.HTTP_404_NOT_FOUND: {"description": "User profile not found"},
        status.HTTP_409_CONFLICT: {"description": "Email is already in use"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Authentication service unavailable"
        },
    },
)
async def verify_profile_email_update(
    request: ProfileEmailVerifyRequest,
    current_user: dict[str, object] = Depends(get_current_user),
) -> ProfileResponse:
    try:
        profile = await verify_profile_email_change(
            str(current_user["id"]), request.code
        )
    except InvalidProfileEmailOtpError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email verification code.",
        ) from None
    except ExpiredProfileEmailOtpError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email verification code expired.",
        ) from None
    except DuplicateProfileEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    except AuthProviderUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from None

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        )

    return ProfileResponse.model_validate(profile)
