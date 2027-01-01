import os

import httpx


class UserNotFoundError(Exception):
    pass


class UserProviderUnavailableError(Exception):
    pass


class UserProviderRequestError(Exception):
    pass


def _supabase_credentials() -> tuple[str, str]:
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not supabase_url or not service_role_key:
        raise UserProviderUnavailableError
    return supabase_url, service_role_key


def _headers(service_role_key: str) -> dict[str, str]:
    return {
        "apikey": service_role_key,
        "Authorization": f"Bearer {service_role_key}",
        "Content-Type": "application/json",
    }


async def update_supabase_user_role(user_id: str, role: str) -> dict:
    supabase_url, service_role_key = _supabase_credentials()
    headers = _headers(service_role_key)
    base_url = f"{supabase_url}/auth/v1/admin/users/{user_id}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            get_response = await client.get(base_url, headers=headers)
            if get_response.status_code == 404:
                raise UserNotFoundError
            if get_response.status_code != 200:
                raise UserProviderRequestError

            try:
                current_user = get_response.json()
            except ValueError as exc:
                raise UserProviderRequestError from exc

            app_metadata = current_user.get("app_metadata")
            if not isinstance(app_metadata, dict):
                app_metadata = {}
            updated_app_metadata = {**app_metadata, "role": role}

            update_response = await client.put(
                base_url,
                headers=headers,
                json={"app_metadata": updated_app_metadata},
            )
            if update_response.status_code == 404:
                raise UserNotFoundError
            if update_response.status_code not in (200, 201):
                raise UserProviderRequestError

            try:
                updated_user = update_response.json()
            except ValueError as exc:
                raise UserProviderRequestError from exc

    except httpx.TimeoutException as exc:
        raise UserProviderRequestError from exc
    except httpx.RequestError as exc:
        raise UserProviderRequestError from exc

    if not isinstance(updated_user, dict):
        raise UserProviderRequestError
    return updated_user
