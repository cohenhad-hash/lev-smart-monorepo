import logging
import os
import secrets
import time
from dataclasses import dataclass

import httpx

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    sign_in_with_supabase,
)
from app.modules.auth.schemas import UserSummary

logger = logging.getLogger(__name__)

OTP_TTL_SECONDS = 300


@dataclass
class _PendingOtp:
    code: str
    expires_at: float
    user: UserSummary


_pending_otps: dict[str, _PendingOtp] = {}


async def _is_two_factor_enabled(email: str) -> bool:
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    api_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not supabase_url or not api_key:
        return False

    url = f"{supabase_url}/rest/v1/users"
    headers = {
        "apikey": api_key,
        "Authorization": f"Bearer {api_key}",
    }
    params = {
        "select": "twoFactorEnabled",
        "email": f"eq.{email}",
        "limit": "1",
    }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return False
        rows = response.json()
        if isinstance(rows, list) and rows:
            return bool(rows[0].get("twoFactorEnabled", False))
    except httpx.RequestError:
        return False

    return False


def _generate_and_log_otp(user: UserSummary) -> str:
    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    normalized_email = user.email.strip().lower()
    _pending_otps[normalized_email] = _PendingOtp(
        code=otp_code,
        expires_at=time.monotonic() + OTP_TTL_SECONDS,
        user=user,
    )
    logger.info("[2FA MOCK OTP] User %s (%s) OTP code: %s", user.email, user.id, otp_code)
    print(f"[2FA MOCK OTP] User {user.email} OTP code: {otp_code}")
    return otp_code


async def authenticate_user(email: str, password: str) -> tuple[UserSummary, bool]:
    user_data = await sign_in_with_supabase(email, password)
    try:
        user = UserSummary(**user_data)
    except (TypeError, ValueError) as exc:
        raise AuthProviderUnavailableError from exc

    two_fa_enabled = await _is_two_factor_enabled(user.email)
    if two_fa_enabled:
        _generate_and_log_otp(user)
        return user, True

    return user, False


def verify_two_factor_code(email: str, code: str) -> UserSummary:
    normalized_email = email.strip().lower()
    pending = _pending_otps.get(normalized_email)
    if pending is None:
        raise ValueError("No pending 2FA code found")

    if time.monotonic() > pending.expires_at:
        _pending_otps.pop(normalized_email, None)
        raise ValueError("2FA code expired")

    if not secrets.compare_digest(pending.code, code.strip()):
        raise ValueError("Invalid 2FA code")

    _pending_otps.pop(normalized_email, None)
    return pending.user
