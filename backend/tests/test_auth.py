"""Authentication API regressions for the current users-table login contract."""
from types import SimpleNamespace
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.main import app
from app.modules.auth import repository
from app.modules.auth.schemas import ProfileResponse, ProfileUpdateRequest


class FakeUsers:
    def __init__(self, rows):
        self.rows = rows
        self.email = None

    def table(self, name):
        assert name == "users"
        return self

    def select(self, columns):
        assert columns == "id, email, role, passwordHash, twoFactorEnabled, isLocked"
        return self

    def eq(self, column, email):
        assert column == "email"
        self.email = email
        return self

    def limit(self, count):
        assert count == 1
        return self

    def execute(self):
        return SimpleNamespace(data=[row for row in self.rows if row["email"] == self.email])


def setup_user(monkeypatch, *, locked=False):
    uid = str(uuid4())
    secret = "test-only-jwt-secret-at-least-32-characters"
    monkeypatch.setenv("JWT_SECRET", secret)
    row = {"id": uid, "email": "student@example.com",
           "role": "student",
           "passwordHash": repository._password_hash.hash("password123"),
           "twoFactorEnabled": False, "isLocked": locked}
    fake = FakeUsers([row])
    monkeypatch.setattr(repository, "_get_supabase_client", lambda: fake)
    return uid, secret


def test_login_returns_user_details_and_application_token(monkeypatch):
    uid, secret = setup_user(monkeypatch)
    response = TestClient(app).post("/api/auth/login",
        json={"email": " Student@example.com ".strip(), "password": "password123"})
    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {"id": uid, "email": "student@example.com", "role": "student"}
    assert body["requiresTwoFactor"] is False
    assert set(body) == {"user", "requiresTwoFactor", "message", "accessToken"}
    assert jwt.decode(body["accessToken"], secret, algorithms=["HS256"])["sub"] == uid
    assert "passwordHash" not in response.text and "refresh_token" not in response.text


def test_login_uses_generic_unauthorized_response_for_bad_credentials(monkeypatch):
    setup_user(monkeypatch)
    client = TestClient(app)
    for email, password in [("unknown@example.com", "wrong"), ("student@example.com", "wrong")]:
        response = client.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid email or password"}


def test_login_rejects_locked_account(monkeypatch):
    setup_user(monkeypatch, locked=True)
    response = TestClient(app).post("/api/auth/login",
        json={"email": "student@example.com", "password": "password123"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_rejects_malformed_email_before_authentication():
    response = TestClient(app).post("/api/auth/login",
        json={"email": "not-an-email", "password": "password123"})
    assert response.status_code == 422


def test_login_reports_missing_supabase_configuration(monkeypatch):
    for name in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
        monkeypatch.delenv(name, raising=False)
    response = TestClient(app).post("/api/auth/login",
        json={"email": "student@example.com", "password": "password123"})
    assert response.status_code == 503
    assert response.json() == {"detail": "Authentication service is unavailable"}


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
