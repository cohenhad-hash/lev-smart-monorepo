import os

import httpx


class InvalidCredentialsError(Exception):
    pass


class AuthProviderUnavailableError(Exception):
    pass


async def sign_in_with_supabase(email: str, password: str) -> dict[str, str]:
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    supabase_anon_key = os.getenv("SUPABASE_ANON_KEY")
    if not supabase_url or not supabase_anon_key:
        raise AuthProviderUnavailableError

    url = f"{supabase_url}/auth/v1/token?grant_type=password"
    headers = {"apikey": supabase_anon_key}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                url,
                headers=headers,
                json={"email": email, "password": password},
            )
    except httpx.TimeoutException as exc:
        raise AuthProviderUnavailableError from exc
    except httpx.RequestError as exc:
        raise AuthProviderUnavailableError from exc

    if response.status_code in (400, 401):
        raise InvalidCredentialsError
    if response.status_code != 200:
        raise AuthProviderUnavailableError

    try:
        payload = response.json()
        user = payload["user"]
        user_id = user["id"]
        user_email = user["email"]
    except (ValueError, KeyError, TypeError) as exc:
        raise AuthProviderUnavailableError from exc

    if not isinstance(user_id, str) or not isinstance(user_email, str):
        raise AuthProviderUnavailableError

    return {"id": user_id, "email": user_email}
