import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.modules.auth import repository
from app.modules.auth.repository import AuthProviderUnavailableError
from app.modules.auth.token_revocation import is_token_revoked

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


def create_access_token(user_id: str) -> str:
    expires_at = datetime.now(timezone.utc) + _TOKEN_LIFETIME
    return jwt.encode(
        {"sub": user_id, "exp": expires_at},
        _jwt_secret(),
        algorithm="HS256",
    )


@dataclass(frozen=True)
class AuthenticatedContext:
    user: dict[str, object]
    access_token: str
    expires_at: float


def get_authenticated_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedContext:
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
        expires_at = payload.get("exp")
        if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)):
            raise jwt.InvalidTokenError("Token expiration is missing.")
        if is_token_revoked(credentials.credentials):
            raise jwt.InvalidTokenError("Token has been revoked.")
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
    return AuthenticatedContext(
        user=user,
        access_token=credentials.credentials,
        expires_at=float(expires_at),
    )


def get_current_user(
    auth: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, object]:
    return auth.user
