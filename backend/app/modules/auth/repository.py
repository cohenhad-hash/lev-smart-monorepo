import os
from functools import lru_cache
from pathlib import Path

import httpx
from dotenv import load_dotenv
from postgrest.exceptions import APIError
from pwdlib import PasswordHash
from supabase import Client, create_client

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

_password_hash = PasswordHash.recommended()


class InvalidCredentialsError(Exception):
    pass


class EmailAlreadyInUseError(Exception):
    pass


class AuthProviderUnavailableError(Exception):
    pass


@lru_cache(maxsize=1)
def _create_supabase_client(url: str, api_key: str) -> Client:
    return create_client(url, api_key)


def _get_supabase_client() -> Client:
    url = os.getenv("SUPABASE_URL")
    api_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not api_key:
        raise AuthProviderUnavailableError("Supabase configuration is missing.")
    return _create_supabase_client(url, api_key)


async def authenticate_credentials_in_db(email: str, password: str) -> dict[str, object]:
    normalized_email = email.strip().lower()
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .select("id, email, role, passwordHash, twoFactorEnabled, isLocked")
            .eq("email", normalized_email)
            .limit(1)
            .execute()
        )
    except APIError as exc:
        raise AuthProviderUnavailableError("Could not query users table.") from exc
    except Exception as exc:
        raise AuthProviderUnavailableError("Authentication store unavailable.") from exc

    rows = response.data or []
    if not rows:
        raise InvalidCredentialsError

    user_row = rows[0]
    if bool(user_row.get("isLocked", False)):
        raise InvalidCredentialsError

    stored_hash = user_row.get("passwordHash")
    if not isinstance(stored_hash, str) or not stored_hash:
        raise InvalidCredentialsError

    if not _password_hash.verify(password, stored_hash):
        raise InvalidCredentialsError

    user_id = user_row.get("id")
    user_email = user_row.get("email")
    user_role = user_row.get("role")
    if (
        not isinstance(user_id, str)
        or not isinstance(user_email, str)
        or not isinstance(user_role, str)
    ):
        raise AuthProviderUnavailableError

    return {
        "id": user_id,
        "email": user_email,
        "role": user_role,
        "twoFactorEnabled": bool(user_row.get("twoFactorEnabled", False)),
    }


def get_user_by_id(user_id: str) -> dict[str, object] | None:
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .select("id, role")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        raise AuthProviderUnavailableError("Could not load the current user.") from exc

    rows = response.data or []
    return rows[0] if rows else None


def get_profile_by_id(user_id: str) -> dict[str, object] | None:
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .select("id,email,fullName,role,isLocked,twoFactorEnabled,createdAt")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        raise AuthProviderUnavailableError("Could not load the user profile.") from exc

    rows = response.data or []
    return rows[0] if rows else None


def update_profile_by_id(
    user_id: str, full_name: str
) -> dict[str, object] | None:
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .update({"fullName": full_name})
            .eq("id", user_id)
            .select("id,email,fullName,role,isLocked,twoFactorEnabled,createdAt")
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        raise AuthProviderUnavailableError("Could not update the user profile.") from exc

    rows = response.data or []
    return rows[0] if rows else None


def email_is_used_by_another_user(email: str, user_id: str) -> bool:
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .select("id")
            .eq("email", email)
            .neq("id", user_id)
            .limit(1)
            .execute()
        )
    except (APIError, httpx.HTTPError) as exc:
        raise AuthProviderUnavailableError("Could not check email availability.") from exc

    return bool(response.data)


def update_profile_email_by_id(
    user_id: str, email: str
) -> dict[str, object] | None:
    try:
        response = (
            _get_supabase_client()
            .table("users")
            .update({"email": email})
            .eq("id", user_id)
            .select("id,email,fullName,role,isLocked,twoFactorEnabled,createdAt")
            .limit(1)
            .execute()
        )
    except APIError as exc:
        if exc.code == "23505":
            raise EmailAlreadyInUseError from exc
        raise AuthProviderUnavailableError("Could not update the user email.") from exc
    except httpx.HTTPError as exc:
        raise AuthProviderUnavailableError("Could not update the user email.") from exc

    rows = response.data or []
    return rows[0] if rows else None


def assign_user_role_with_audit(
    admin_id: str,
    target_user_id: str,
    new_role: str,
) -> dict[str, object] | None:
    try:
        response = _get_supabase_client().rpc(
            "assign_user_role_with_audit",
            {
                "p_admin_id": admin_id,
                "p_target_user_id": target_user_id,
                "p_new_role": new_role,
            },
        ).execute()
    except (APIError, httpx.HTTPError) as exc:
        raise AuthProviderUnavailableError(
            "Could not update the user's role and audit log."
        ) from exc

    if response.data is None:
        return None
    if isinstance(response.data, dict):
        return response.data
    raise AuthProviderUnavailableError("Role update returned an invalid response.")
