import asyncio
import logging
import secrets
import time
from dataclasses import dataclass

from app.modules.auth.repository import (
    AuthProviderUnavailableError,
    EmailAlreadyInUseError,
    authenticate_credentials_in_db,
    email_is_used_by_another_user,
    get_profile_by_id,
    update_profile_email_by_id,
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


@dataclass
class _PendingProfileEmailOtp:
    code: str
    expires_at: float


_pending_otps: dict[str, _PendingOtp] = {}
_pending_profile_email_otps: dict[tuple[str, str], _PendingProfileEmailOtp] = {}


class CurrentEmailUnchangedError(Exception):
    pass


class DuplicateProfileEmailError(Exception):
    pass


class InvalidProfileEmailOtpError(Exception):
    pass


class ExpiredProfileEmailOtpError(Exception):
    pass


class ProfileNotFoundError(Exception):
    pass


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
        user = UserSummary(
            id=str(record["id"]),
            email=str(record["email"]),
            role=str(record["role"]),
        )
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


async def request_profile_email_change(user_id: str, new_email: str) -> None:
    normalized_email = new_email.strip().lower()
    profile = await get_user_profile(user_id)
    if profile is None:
        raise ProfileNotFoundError
    current_email = str(profile.get("email", "")).strip().lower()
    if normalized_email == current_email:
        raise CurrentEmailUnchangedError

    email_in_use = await asyncio.to_thread(
        email_is_used_by_another_user, normalized_email, user_id
    )
    if email_in_use:
        raise DuplicateProfileEmailError

    for pending_key in list(_pending_profile_email_otps):
        if pending_key[0] == user_id:
            _pending_profile_email_otps.pop(pending_key, None)

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    _pending_profile_email_otps[(user_id, normalized_email)] = _PendingProfileEmailOtp(
        code=otp_code,
        expires_at=time.monotonic() + OTP_TTL_SECONDS,
    )
    logger.info(
        "[PROFILE EMAIL MOCK OTP] User %s, new email %s, OTP code: %s",
        user_id,
        normalized_email,
        otp_code,
    )
    print(
        f"[PROFILE EMAIL MOCK OTP] User {user_id}, "
        f"new email {normalized_email}, OTP code: {otp_code}"
    )


async def verify_profile_email_change(
    user_id: str, code: str
) -> dict[str, object] | None:
    pending_key = next(
        (key for key in _pending_profile_email_otps if key[0] == user_id),
        None,
    )
    if pending_key is None:
        raise InvalidProfileEmailOtpError

    pending = _pending_profile_email_otps[pending_key]
    if time.monotonic() > pending.expires_at:
        _pending_profile_email_otps.pop(pending_key, None)
        raise ExpiredProfileEmailOtpError
    if not secrets.compare_digest(pending.code, code):
        raise InvalidProfileEmailOtpError

    _pending_profile_email_otps.pop(pending_key, None)
    try:
        return await asyncio.to_thread(
            update_profile_email_by_id, user_id, pending_key[1]
        )
    except EmailAlreadyInUseError as exc:
        raise DuplicateProfileEmailError from exc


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
