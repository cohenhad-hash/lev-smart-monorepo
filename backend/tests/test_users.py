import asyncio

import pytest
from pydantic import ValidationError

from app.modules.users.repository import UserNotFoundError
from app.modules.users.schemas import RoleUpdateRequest
from app.modules.users.service import assign_user_role


def test_role_update_accepts_canonical_and_hebrew_roles():
    assert RoleUpdateRequest(role="student").role == "student"
    assert RoleUpdateRequest(role="מתרגל").role == "מתרגל"


def test_role_update_rejects_unknown_role():
    with pytest.raises(ValidationError):
        RoleUpdateRequest(role="owner")


def test_assign_role_normalizes_hebrew_alias(monkeypatch):
    async def fake_update(user_id: str, role: str):
        assert user_id == "user-123"
        assert role == "ta"
        return {
            "id": "user-123",
            "email": "student@example.com",
            "app_metadata": {"role": "ta"},
        }

    monkeypatch.setattr(
        "app.modules.users.service.update_supabase_user_role",
        fake_update,
    )

    result = asyncio.run(assign_user_role("user-123", "מתרגל"))

    assert result.id == "user-123"
    assert result.email == "student@example.com"
    assert result.role == "ta"


def test_assign_role_preserves_not_found(monkeypatch):
    async def fake_update(user_id: str, role: str):
        raise UserNotFoundError

    monkeypatch.setattr(
        "app.modules.users.service.update_supabase_user_role",
        fake_update,
    )

    with pytest.raises(UserNotFoundError):
        asyncio.run(assign_user_role("missing", "student"))
