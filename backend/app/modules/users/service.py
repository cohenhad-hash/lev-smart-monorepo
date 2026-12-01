from .repository import (
    UserNotFoundError,
    UserProviderUnavailableError,
    UserProviderRequestError,
    update_supabase_user_role,
)
from .schemas import RoleName, UserResponse


ROLE_ALIASES = {
    "student": "student",
    "lecturer": "lecturer",
    "ta": "ta",
    "admin": "admin",
    "סטודנט": "student",
    "מרצה": "lecturer",
    "מתרגל": "ta",
    "אדמין": "admin",
}


async def assign_user_role(user_id: str, requested_role: RoleName) -> UserResponse:
    role = ROLE_ALIASES[requested_role]

    try:
        updated_user = await update_supabase_user_role(user_id, role)
    except (
        UserNotFoundError,
        UserProviderUnavailableError,
        UserProviderRequestError,
    ):
        raise

    user_id_value = updated_user.get("id")
    if not isinstance(user_id_value, str):
        raise UserProviderUnavailableError

    app_metadata = updated_user.get("app_metadata")
    if not isinstance(app_metadata, dict):
        app_metadata = {}
    resolved_role = app_metadata.get("role")
    if not isinstance(resolved_role, str):
        resolved_role = role

    email = updated_user.get("email")
    if not isinstance(email, str):
        email = None

    return UserResponse(id=user_id_value, email=email, role=resolved_role)
