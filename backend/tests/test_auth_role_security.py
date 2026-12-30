import os
import unittest
from unittest.mock import ANY, AsyncMock, Mock, patch

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth import repository
from app.modules.auth.schemas import UserSummary
from app.modules.auth.security import create_access_token

ADMIN_ID = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
TARGET_ID = "4db418bb-7c74-4539-8ed9-2dc067c002b4"
TEST_SECRET = "test-only-secret-that-is-at-least-32-chars"


class AuthRoleSecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.environment = patch.dict(os.environ, {"JWT_SECRET": TEST_SECRET})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def _token(self, user_id=ADMIN_ID):
        return create_access_token(user_id)

    def _role_payload(self, role="student"):
        return {"userId": TARGET_ID, "role": role}

    def _admin_lookup(self):
        return patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": ADMIN_ID, "role": "admin"},
        )

    def test_role_change_without_token_returns_401(self):
        with patch("app.modules.auth.repository.get_user_by_id") as lookup:
            response = self.client.patch(
                "/auth/role",
                json=self._role_payload(),
            )

        self.assertEqual(response.status_code, 401)
        lookup.assert_not_called()

    def test_profile_without_token_returns_401(self):
        response = self.client.get("/api/auth/profile")
        self.assertEqual(response.status_code, 401)

    def test_role_change_with_invalid_token_returns_401(self):
        response = self.client.patch(
            "/auth/role",
            headers={"Authorization": "Bearer invalid"},
            json=self._role_payload(),
        )
        self.assertEqual(response.status_code, 401)

    def test_profile_with_invalid_token_returns_401(self):
        response = self.client.get(
            "/api/auth/profile",
            headers={"Authorization": "Bearer invalid"},
        )
        self.assertEqual(response.status_code, 401)

    def test_profile_returns_only_the_authenticated_users_safe_fields(self):
        profile = {
            "id": ADMIN_ID,
            "email": "admin@example.com",
            "fullName": "Admin User",
            "role": "admin",
            "isLocked": False,
            "twoFactorEnabled": False,
            "createdAt": "2026-01-01T00:00:00Z",
            "passwordHash": "must-not-be-returned",
        }
        with self._admin_lookup(), patch(
            "app.modules.auth.service.get_profile_by_id",
            return_value=profile,
        ) as get_profile:
            response = self.client.get(
                "/api/auth/profile",
                headers={"Authorization": f"Bearer {self._token()}"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "id": ADMIN_ID,
                "email": "admin@example.com",
                "fullName": "Admin User",
                "role": "admin",
                "isLocked": False,
                "twoFactorEnabled": False,
                "createdAt": "2026-01-01T00:00:00Z",
            },
        )
        get_profile.assert_called_once_with(ADMIN_ID)

    def test_profile_patch_updates_only_authenticated_users_name(self):
        updated_profile = {
            "id": ADMIN_ID,
            "email": "admin@example.com",
            "fullName": "Updated Name",
            "role": "admin",
            "isLocked": False,
            "twoFactorEnabled": False,
            "createdAt": "2026-01-01T00:00:00Z",
            "passwordHash": "must-not-be-returned",
        }
        with self._admin_lookup(), patch(
            "app.modules.auth.router.update_user_profile",
            new=AsyncMock(return_value=updated_profile),
        ) as update_profile:
            response = self.client.patch(
                "/api/auth/profile",
                headers={"Authorization": f"Bearer {self._token()}"},
                json={"fullName": " Updated Name "},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fullName"], "Updated Name")
        self.assertNotIn("passwordHash", response.json())
        update_profile.assert_awaited_once_with(ADMIN_ID, "Updated Name")

    def test_profile_patch_without_token_returns_401(self):
        with patch("app.modules.auth.router.update_user_profile") as update_profile:
            response = self.client.patch(
                "/api/auth/profile",
                json={"fullName": "Updated Name"},
            )

        self.assertEqual(response.status_code, 401)
        update_profile.assert_not_called()

    def test_profile_patch_rejects_extra_sensitive_fields(self):
        with self._admin_lookup(), patch(
            "app.modules.auth.router.update_user_profile",
            new=AsyncMock(),
        ) as update_profile:
            response = self.client.patch(
                "/api/auth/profile",
                headers={"Authorization": f"Bearer {self._token()}"},
                json={"fullName": "Updated Name", "role": "admin"},
            )

        self.assertEqual(response.status_code, 422)
        update_profile.assert_not_awaited()

    def test_non_admin_cannot_change_role(self):
        with patch(
            "app.modules.auth.repository.get_user_by_id",
            return_value={"id": ADMIN_ID, "role": "user"},
        ), patch("app.auth.routes.assign_user_role") as update_role:
            response = self.client.patch(
                "/auth/role",
                headers={"Authorization": f"Bearer {self._token()}"},
                json=self._role_payload(),
            )

        self.assertEqual(response.status_code, 403)
        update_role.assert_not_called()

    def test_admin_can_change_role(self):
        updated_user = {
            "id": TARGET_ID,
            "email": "target@example.com",
            "fullName": "Target User",
            "role": "student",
            "isLocked": False,
            "twoFactorEnabled": False,
            "createdAt": "2026-01-01T00:00:00Z",
        }
        with self._admin_lookup(), patch(
            "app.auth.routes.assign_user_role",
            return_value=updated_user,
        ) as update_role:
            response = self.client.patch(
                "/auth/role",
                headers={"Authorization": f"Bearer {self._token()}"},
                json=self._role_payload(),
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "student")
        update_role.assert_called_once_with(ANY, "student", ADMIN_ID)

    def test_invalid_role_is_rejected(self):
        with self._admin_lookup():
            response = self.client.patch(
                "/auth/role",
                headers={"Authorization": f"Bearer {self._token()}"},
                json=self._role_payload("ta"),
            )

        self.assertEqual(response.status_code, 422)

    def test_role_change_calls_atomic_audit_rpc(self):
        updated_user = {"id": TARGET_ID, "role": "student"}
        client = Mock()
        client.rpc.return_value.execute.return_value.data = updated_user

        with patch.object(repository, "_get_supabase_client", return_value=client):
            result = repository.assign_user_role_with_audit(
                ADMIN_ID,
                TARGET_ID,
                "student",
            )

        self.assertEqual(result, updated_user)
        client.rpc.assert_called_once_with(
            "assign_user_role_with_audit",
            {
                "p_admin_id": ADMIN_ID,
                "p_target_user_id": TARGET_ID,
                "p_new_role": "student",
            },
        )

    def test_profile_repository_selects_only_safe_fields_for_user_id(self):
        client = Mock()
        client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": ADMIN_ID}
        ]

        with patch.object(repository, "_get_supabase_client", return_value=client):
            result = repository.get_profile_by_id(ADMIN_ID)

        self.assertEqual(result, {"id": ADMIN_ID})
        client.table.assert_called_once_with("users")
        client.table.return_value.select.assert_called_once_with(
            "id,email,fullName,role,isLocked,twoFactorEnabled,createdAt"
        )
        client.table.return_value.select.return_value.eq.assert_called_once_with(
            "id", ADMIN_ID
        )

    def test_login_returns_signed_token_without_2fa(self):
        user = UserSummary(id=ADMIN_ID, email="admin@example.com", role="admin")
        with patch(
            "app.modules.auth.router.authenticate_user",
            new=AsyncMock(return_value=(user, False)),
        ):
            response = self.client.post(
                "/api/auth/login",
                json={"email": user.email, "password": "valid-password"},
            )

        self.assertEqual(response.status_code, 200)
        claims = jwt.decode(
            response.json()["accessToken"],
            TEST_SECRET,
            algorithms=["HS256"],
        )
        self.assertEqual(claims["sub"], ADMIN_ID)

    def test_login_does_not_return_token_before_2fa(self):
        user = UserSummary(id=ADMIN_ID, email="admin@example.com", role="admin")
        with patch(
            "app.modules.auth.router.authenticate_user",
            new=AsyncMock(return_value=(user, True)),
        ):
            response = self.client.post(
                "/api/auth/login",
                json={"email": user.email, "password": "valid-password"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["requiresTwoFactor"])
        self.assertIsNone(response.json()["accessToken"])

    def test_2fa_verification_returns_signed_token(self):
        user = UserSummary(id=ADMIN_ID, email="admin@example.com", role="admin")
        with patch(
            "app.modules.auth.router.verify_two_factor_code",
            return_value=user,
        ):
            response = self.client.post(
                "/api/auth/2fa/verify",
                json={"email": user.email, "code": "123456"},
            )

        self.assertEqual(response.status_code, 200)
        claims = jwt.decode(
            response.json()["accessToken"],
            TEST_SECRET,
            algorithms=["HS256"],
        )
        self.assertEqual(claims["sub"], ADMIN_ID)


if __name__ == "__main__":
    unittest.main()
