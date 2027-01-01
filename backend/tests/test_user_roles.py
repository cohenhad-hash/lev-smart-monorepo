from datetime import datetime, timezone
from uuid import uuid4

from pydantic import ValidationError

from app.modules.user_roles.schemas import UserRecord, UserResponse

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


def make_user_record(role="user", failed_attempts=0):
    return UserRecord(
        id=uuid4(),
        email="person@example.test",
        passwordHash="test-hash",
        fullName="Test User",
        role=role,
        isLocked=False,
        twoFactorEnabled=False,
        failed_attempts=failed_attempts,
        lockout_until=None,
        createdAt=NOW,
    )


def test_user_record_accepts_all_supported_roles():
    for role in ("user", "student", "lecturer", "admin"):
        assert make_user_record(role=role).role == role


def test_user_record_rejects_unknown_role():
    try:
        make_user_record(role="owner")
    except ValidationError:
        pass
    else:
        raise AssertionError("Unknown role was accepted")


def test_user_record_rejects_negative_failed_attempts():
    try:
        make_user_record(failed_attempts=-1)
    except ValidationError:
        pass
    else:
        raise AssertionError("Negative failed_attempts was accepted")


def test_user_response_does_not_expose_password_hash():
    response = UserResponse(
        id=uuid4(),
        email="person@example.test",
        fullName="Test User",
        role="student",
        isLocked=False,
        twoFactorEnabled=False,
        createdAt=NOW,
    )
    payload = response.model_dump(by_alias=True)

    assert "passwordHash" not in payload
    assert "password_hash" not in payload
