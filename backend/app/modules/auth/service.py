from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    sign_in_with_supabase,
)
from app.modules.auth.schemas import UserSummary


async def authenticate_user(email: str, password: str) -> UserSummary:
    user = await sign_in_with_supabase(email, password)
    try:
        return UserSummary(**user)
    except (TypeError, ValueError) as exc:
        raise AuthProviderUnavailableError from exc
