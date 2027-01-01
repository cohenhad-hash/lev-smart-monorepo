import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.modules.auth.dependencies import require_any_permission, require_permission
from app.modules.auth.permissions import Permission
from app.modules.auth.security import get_current_user


@pytest.fixture
def client_and_user_override():
    app = FastAPI()
    app.get("/protected")(protected_endpoint)
    app.get("/any-protected")(any_protected_endpoint)
    client = TestClient(app)
    current_user = {"id": "test-user", "role": "admin"}

    def override_current_user() -> dict[str, object]:
        return current_user

    app.dependency_overrides[get_current_user] = override_current_user
    return client, current_user, app


def protected_endpoint(
    current_user: dict[str, object] = Depends(
        require_permission(Permission.ROLES_MANAGE)
    ),
) -> dict[str, object]:
    return current_user


def any_protected_endpoint(
    current_user: dict[str, object] = Depends(
        require_any_permission(
            Permission.COURSES_VIEW,
            Permission.ASSIGNMENTS_VIEW,
        )
    ),
) -> dict[str, object]:
    return current_user


def test_authorized_role_gets_current_user(client_and_user_override):
    client, current_user, _ = client_and_user_override

    response = client.get("/protected")

    assert response.status_code == 200
    assert response.json() == current_user


def test_authenticated_user_without_permission_is_forbidden(
    client_and_user_override,
):
    client, current_user, _ = client_and_user_override
    current_user["role"] = "student"

    response = client.get("/protected")

    assert response.status_code == 403
    assert response.json() == {
        "detail": {
            "code": "FORBIDDEN",
            "message": "You do not have permission to perform this action.",
            "required_permission": Permission.ROLES_MANAGE.value,
        }
    }


def test_unauthenticated_user_is_unauthorized(client_and_user_override):
    client, _, app = client_and_user_override
    app.dependency_overrides.pop(get_current_user)

    response = client.get("/protected")

    assert response.status_code == 401


@pytest.mark.parametrize("role", [None, "unknown"])
def test_missing_or_unknown_role_is_forbidden(
    client_and_user_override,
    role,
):
    client, current_user, _ = client_and_user_override
    current_user["role"] = role

    response = client.get("/protected")

    assert response.status_code == 403
    assert response.json() == {
        "detail": {
            "code": "FORBIDDEN",
            "message": "You do not have permission to perform this action.",
            "required_permission": Permission.ROLES_MANAGE.value,
        }
    }


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [("student", 200), ("lecturer", 200), ("user", 403)],
)
def test_any_permission_allows_at_least_one_match_and_blocks_otherwise(
    client_and_user_override,
    role,
    expected_status,
):
    client, current_user, _ = client_and_user_override
    current_user["role"] = role

    response = client.get("/any-protected")

    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json() == current_user
    else:
        assert response.json() == {
            "detail": {
                "code": "FORBIDDEN",
                "message": "You do not have permission to perform this action.",
                "required_permission": [
                    Permission.COURSES_VIEW.value,
                    Permission.ASSIGNMENTS_VIEW.value,
                ],
            }
        }
