from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.main import app
from app.modules.auth import repository
from app.modules.auth.schemas import ProfileResponse, ProfileUpdateRequest


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


class FakeAsyncClient:
    response = None
    request = None

    def __init__(self, timeout):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, *, headers, json):
        type(self).request = {
            "url": url,
            "headers": headers,
            "json": json,
            "timeout": self.timeout,
        }
        return type(self).response


def test_login_returns_only_basic_user_details(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co/")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    FakeAsyncClient.response = FakeResponse(
        200,
        {
            "user": {"id": "user-123", "email": "student@example.com"},
            "access_token": "must-not-be-returned",
            "refresh_token": "must-not-be-returned",
        },
    )
    monkeypatch.setattr(repository.httpx, "AsyncClient", FakeAsyncClient)

    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "password123"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "user": {"id": "user-123", "email": "student@example.com"}
    }
    assert FakeAsyncClient.request == {
        "url": "https://example.supabase.co/auth/v1/token?grant_type=password",
        "headers": {"apikey": "public-test-key"},
        "json": {"email": "student@example.com", "password": "password123"},
        "timeout": 10.0,
    }


def test_login_uses_generic_unauthorized_response_for_bad_credentials(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    FakeAsyncClient.response = FakeResponse(
        400, {"message": "User not found"}
    )
    monkeypatch.setattr(repository.httpx, "AsyncClient", FakeAsyncClient)

    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "unknown@example.com", "password": "wrong"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_rejects_malformed_email_before_authentication():
    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "not-an-email", "password": "password123"},
    )

    assert response.status_code == 422


def test_login_reports_missing_supabase_configuration(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)

    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={"email": "student@example.com", "password": "password123"},
        )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Authentication service is unavailable"
    }


def test_profile_update_strips_whitespace_and_rejects_blank_names():
    request = ProfileUpdateRequest(fullName="  Ada Lovelace  ")

    assert request.fullName == "Ada Lovelace"
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(fullName="   ")


@pytest.mark.parametrize(
    "field",
    ["id", "role", "email", "isLocked", "twoFactorEnabled", "passwordHash"],
)
def test_profile_update_rejects_sensitive_fields(field):
    with pytest.raises(ValidationError):
        ProfileUpdateRequest.model_validate({"fullName": "Ada", field: "value"})


def test_profile_response_does_not_serialize_password_hash():
    response = ProfileResponse(
        id="user-123",
        email="ada@example.com",
        fullName="Ada Lovelace",
        role="student",
        isLocked=False,
        twoFactorEnabled=False,
        createdAt="2026-01-01T00:00:00Z",
        passwordHash="must-not-be-returned",
    )

    assert "passwordHash" not in response.model_dump(by_alias=True)
