from time import perf_counter

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth import repository


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


@pytest.fixture
def mocked_supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    state = {
        "status_code": 200,
        "payload": {
            "user": {
                "id": "user-123",
                "email": "student@example.com",
                "password": "must-not-be-returned",
                "password_hash": "must-not-be-returned",
            }
        },
        "requests": [],
    }

    class FakeAsyncClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, *, headers, json):
            state["requests"].append(
                {
                    "url": url,
                    "headers": headers,
                    "json": json,
                    "timeout": self.timeout,
                }
            )
            return FakeResponse(state["status_code"], state["payload"])

    monkeypatch.setattr(repository.httpx, "AsyncClient", FakeAsyncClient)
    return state


def test_login_delegates_password_verification_to_supabase_and_filters_secrets(
    mocked_supabase,
):
    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "correct-password"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "user": {"id": "user-123", "email": "student@example.com"}
    }
    assert mocked_supabase["requests"][0]["url"] == (
        "https://example.supabase.co/auth/v1/token?grant_type=password"
    )
    assert "password" not in response.json()
    assert "password_hash" not in response.json()


@pytest.mark.parametrize(
    ("email", "password", "provider_status"),
    [
        ("student@example.com", "wrong-password", 401),
        ("unknown@example.com", "wrong-password", 400),
    ],
)
def test_invalid_credentials_have_the_same_generic_response(
    mocked_supabase, email, password, provider_status
):
    mocked_supabase["status_code"] = provider_status
    mocked_supabase["payload"] = {"message": "provider-specific error"}

    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_response_time_with_mocked_supabase_is_under_one_second(
    mocked_supabase,
):
    client = TestClient(app)

    started_at = perf_counter()
    response = client.post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "correct-password"},
    )
    elapsed_seconds = perf_counter() - started_at

    assert response.status_code == 200
    assert elapsed_seconds < 1.0
