import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.modules.auth import repository
from app.modules.auth.repository import AuthProviderUnavailableError

_bearer_scheme = HTTPBearer(auto_error=False)
_TOKEN_LIFETIME = timedelta(hours=1)
_MINIMUM_SECRET_LENGTH = 32


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < _MINIMUM_SECRET_LENGTH:
        raise AuthProviderUnavailableError(
            "JWT_SECRET must be configured with at least 32 characters."
        )
    return secret


def create_access_token(user_id: str, *, mfa_verified: bool = False) -> str:
    expires_at = datetime.now(timezone.utc) + _TOKEN_LIFETIME
    return jwt.encode(
        {"sub": user_id, "exp": expires_at, "mfa": mfa_verified},
        _jwt_secret(),
        algorithm="HS256",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict[str, object]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            _jwt_secret(),
            algorithms=["HS256"],
        )
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise jwt.InvalidTokenError("Token subject is missing.")
        UUID(user_id)
    except AuthProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from exc
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    try:
        user = repository.get_user_by_id(user_id)
    except AuthProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    two_factor_enabled = user.get("twoFactorEnabled")
    if not isinstance(two_factor_enabled, bool):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Two-factor authentication status is unavailable.",
        )
    if two_factor_enabled and payload.get("mfa") is not True:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Two-factor authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user
