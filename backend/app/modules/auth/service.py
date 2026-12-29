import asyncio
import logging
import secrets
import time
from dataclasses import dataclass

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    authenticate_credentials_in_db,
    get_profile_by_id,
    update_profile_by_id,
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
    record = await authenticate_credentials_in_db(email, password)
    two_fa_enabled = bool(record.get("twoFactorEnabled", False))

    try:
        user = UserSummary(id=str(record["id"]), email=str(record["email"]))
    except (TypeError, ValueError, KeyError) as exc:
        raise AuthProviderUnavailableError from exc

    if two_fa_enabled:
        _generate_and_log_otp(user)
        return user, True

    return user, False


async def get_user_profile(user_id: str) -> dict[str, object] | None:
    return await asyncio.to_thread(get_profile_by_id, user_id)


async def update_user_profile(
    user_id: str, full_name: str
) -> dict[str, object] | None:
    return await asyncio.to_thread(update_profile_by_id, user_id, full_name)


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
