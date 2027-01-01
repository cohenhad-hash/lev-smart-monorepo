import time
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.modules.auth import service
from app.modules.auth.security import create_access_token

USER_ID = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
JWT_SECRET = "test-only-secret-that-is-at-least-32-chars"


@pytest.fixture
def auth_context(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)
    return TestClient(app), {"Authorization": f"Bearer {create_access_token(USER_ID)}"}


def _profile(email="current@example.com"):
    return {
        "id": USER_ID,
        "email": email,
        "fullName": "Current User",
        "role": "student",
        "isLocked": False,
        "twoFactorEnabled": True,
        "createdAt": "2026-01-01T00:00:00Z",
    }


def test_profile_email_change_request_and_verification_succeed(auth_context):
    service._pending_profile_email_otps.clear()
    client, headers = auth_context
    updated_profile = _profile("new@example.com")

    with (
        patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ),
        patch.object(service, "get_user_profile", new=AsyncMock(return_value=_profile())),
        patch.object(service, "email_is_used_by_another_user", return_value=False),
        patch.object(service.secrets, "randbelow", return_value=123),
        patch.object(service, "update_profile_email_by_id", return_value=updated_profile) as update,
    ):
        request_response = client.post(
            "/api/auth/profile/email/request",
            headers=headers,
            json={"newEmail": "NEW@example.com"},
        )
        verify_response = client.post(
            "/api/auth/profile/email/verify",
            headers=headers,
            json={"code": "000123"},
        )
        replay_response = client.post(
            "/api/auth/profile/email/verify",
            headers=headers,
            json={"code": "000123"},
        )

    assert request_response.status_code == 200
    assert verify_response.status_code == 200
    assert verify_response.json()["email"] == "new@example.com"
    assert "accessToken" not in verify_response.json()
    assert replay_response.status_code == 401
    update.assert_called_once_with(USER_ID, "new@example.com")
    service._pending_profile_email_otps.clear()


def test_profile_email_request_rejects_duplicate_email(auth_context):
    client, headers = auth_context
    with (
        patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ),
        patch.object(service, "get_user_profile", new=AsyncMock(return_value=_profile())),
        patch.object(service, "email_is_used_by_another_user", return_value=True),
    ):
        response = client.post(
            "/api/auth/profile/email/request",
            headers=headers,
            json={"newEmail": "taken@example.com"},
        )

    assert response.status_code == 409


def test_profile_email_request_rejects_current_email(auth_context):
    client, headers = auth_context
    with (
        patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ),
        patch.object(service, "get_user_profile", new=AsyncMock(return_value=_profile())),
        patch.object(service, "email_is_used_by_another_user") as check_email,
    ):
        response = client.post(
            "/api/auth/profile/email/request",
            headers=headers,
            json={"newEmail": "CURRENT@example.com"},
        )

    assert response.status_code == 400
    check_email.assert_not_called()


def test_profile_email_verify_rejects_wrong_code_with_401(auth_context):
    client, headers = auth_context
    pending_key = (USER_ID, "new@example.com")
    service._pending_profile_email_otps[pending_key] = service._PendingProfileEmailOtp(
        code="123456", expires_at=time.monotonic() + 30
    )
    try:
        with patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ):
            response = client.post(
                "/api/auth/profile/email/verify",
                headers=headers,
                json={"code": "000000"},
            )
        assert response.status_code == 401
        assert pending_key in service._pending_profile_email_otps
    finally:
        service._pending_profile_email_otps.pop(pending_key, None)


def test_profile_email_verify_rejects_expired_code_with_400(auth_context):
    client, headers = auth_context
    pending_key = (USER_ID, "new@example.com")
    service._pending_profile_email_otps[pending_key] = service._PendingProfileEmailOtp(
        code="123456", expires_at=time.monotonic() - 1
    )
    try:
        with patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ):
            response = client.post(
                "/api/auth/profile/email/verify",
                headers=headers,
                json={"code": "123456"},
            )
        assert response.status_code == 400
        assert pending_key not in service._pending_profile_email_otps
    finally:
        service._pending_profile_email_otps.pop(pending_key, None)


def test_profile_email_endpoints_require_authentication():
    client = TestClient(app)
    with (
        patch("app.modules.auth.router.request_profile_email_change") as request_email,
        patch("app.modules.auth.router.verify_profile_email_change") as verify_email,
    ):
        request_response = client.post(
            "/api/auth/profile/email/request",
            json={"newEmail": "new@example.com"},
        )
        verify_response = client.post(
            "/api/auth/profile/email/verify",
            json={"code": "123456"},
        )

    assert request_response.status_code == 401
    assert verify_response.status_code == 401
    request_email.assert_not_called()
    verify_email.assert_not_called()


def test_profile_patch_rejects_email_field(auth_context):
    client, headers = auth_context
    with (
        patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student"},
        ),
        patch("app.modules.auth.router.update_user_profile", new=AsyncMock()) as update,
    ):
        response = client.patch(
            "/api/auth/profile",
            headers=headers,
            json={"fullName": "Current User", "email": "new@example.com"},
        )

    assert response.status_code == 422
    update.assert_not_awaited()
