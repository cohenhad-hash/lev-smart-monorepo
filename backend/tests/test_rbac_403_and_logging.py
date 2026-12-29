import logging

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.modules.auth.dependencies import require_any_permission, require_permission
from app.modules.auth.permissions import Permission
from app.modules.auth.security import get_current_user

_LOG_NAME = "lev_smart.security.rbac"
_FORBIDDEN_MESSAGE = "You do not have permission to perform this action."
_SECRET_TOKEN = "super-secret-jwt-123"


@pytest.fixture
def rbac_client():
    app = FastAPI()
    def protected_endpoint(
        current_user: dict[str, object] = Depends(
            require_permission(Permission.ROLES_MANAGE)
        ),
    ) -> dict[str, object]:
        return current_user

    def any_protected_endpoint(
        current_user: dict[str, object] = Depends(
            require_any_permission(
                Permission.COURSES_CREATE,
                Permission.ASSIGNMENTS_GRADE,
            )
        ),
    ) -> dict[str, object]:
        return current_user

    def allowed_endpoint(
        current_user: dict[str, object] = Depends(
            require_permission(Permission.COURSES_VIEW)
        ),
    ) -> dict[str, object]:
        return current_user

    app.get("/protected")(protected_endpoint)
    app.get("/any-protected")(any_protected_endpoint)
    app.get("/allowed")(allowed_endpoint)
    current_user = {
        "id": "test-user-123",
        "email": "student@example.com",
        "role": "student",
    }

    def override_current_user() -> dict[str, object]:
        return current_user

    app.dependency_overrides[get_current_user] = override_current_user
    return TestClient(app), current_user


def test_permission_denial_has_uniform_detail_and_audit_log(
    rbac_client,
    caplog,
):
    client, _ = rbac_client

    with caplog.at_level(logging.WARNING, logger=_LOG_NAME):
        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {_SECRET_TOKEN}"},
        )

    assert response.status_code == 403
    assert response.json() == {
        "detail": {
            "code": "FORBIDDEN",
            "message": _FORBIDDEN_MESSAGE,
            "required_permission": Permission.ROLES_MANAGE.value,
        }
    }
    denial_records = [record for record in caplog.records if record.name == _LOG_NAME]
    assert len(denial_records) == 1
    record = denial_records[0]
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert "RBAC_ACCESS_DENIED" in message
    assert "test-user-123" in message
    assert "student@example.com" in message
    assert "role=student" in message
    assert Permission.ROLES_MANAGE.value in message
    assert "method=GET" in message
    assert "path=/protected" in message
    assert _SECRET_TOKEN not in caplog.text


def test_any_permission_denial_lists_required_permissions(
    rbac_client,
    caplog,
):
    client, _ = rbac_client

    with caplog.at_level(logging.WARNING, logger=_LOG_NAME):
        response = client.get("/any-protected")

    assert response.status_code == 403
    assert response.json() == {
        "detail": {
            "code": "FORBIDDEN",
            "message": _FORBIDDEN_MESSAGE,
            "required_permission": [
                Permission.COURSES_CREATE.value,
                Permission.ASSIGNMENTS_GRADE.value,
            ],
        }
    }
    denial_records = [record for record in caplog.records if record.name == _LOG_NAME]
    assert len(denial_records) == 1
    message = denial_records[0].getMessage()
    assert denial_records[0].levelno == logging.WARNING
    assert "RBAC_ACCESS_DENIED" in message
    assert "test-user-123" in message
    assert "student@example.com" in message
    assert "role=student" in message
    assert Permission.COURSES_CREATE.value in message
    assert Permission.ASSIGNMENTS_GRADE.value in message
    assert "method=GET" in message
    assert "path=/any-protected" in message


def test_authorized_request_does_not_log_access_denial(rbac_client, caplog):
    client, current_user = rbac_client

    with caplog.at_level(logging.WARNING, logger=_LOG_NAME):
        response = client.get("/allowed")

    assert response.status_code == 200
    assert response.json() == current_user
    assert not [record for record in caplog.records if record.name == _LOG_NAME]
