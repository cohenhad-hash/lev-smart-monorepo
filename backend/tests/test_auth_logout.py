import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth import repository
from app.modules.auth.security import create_access_token
from app.modules.auth.token_revocation import TokenRevocationStore

TEST_SECRET = "test-only-logout-jwt-secret-with-32-chars"


class AuthLogoutTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.environment = patch.dict(os.environ, {"JWT_SECRET": TEST_SECRET})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def _token(self, user_id=None):
        return create_access_token(user_id or str(uuid4()))

    def test_logout_without_token_returns_401(self):
        response = self.client.post("/auth/logout")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Authentication required."})

    def test_logout_with_invalid_token_returns_generic_401(self):
        response = self.client.post(
            "/auth/logout",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json(),
            {"detail": "Invalid or expired authentication token."},
        )
        self.assertNotIn("invalid-token", response.text)

    def test_logout_revokes_token_for_existing_protected_routes(self):
        user_id = str(uuid4())
        token = self._token(user_id)
        headers = {"Authorization": f"Bearer {token}"}

        with patch.object(
            repository,
            "get_user_by_id",
            return_value={"id": user_id, "role": "student"},
        ) as get_user:
            logout_response = self.client.post("/auth/logout", headers=headers)

        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(
            logout_response.json(),
            {"success": True, "message": "Logged out successfully."},
        )
        get_user.assert_called_once_with(user_id)

        with patch.object(repository, "get_user_by_id") as get_user:
            protected_response = self.client.patch(
                "/auth/role",
                headers=headers,
                json={"userId": str(uuid4()), "role": "student"},
            )

        self.assertEqual(protected_response.status_code, 401)
        get_user.assert_not_called()

    def test_logout_revocation_blocks_team1_jwt_in_submission_chat(self):
        user_id = str(uuid4())
        token = self._token(user_id)
        headers = {"Authorization": f"Bearer {token}"}

        with patch.object(
            repository,
            "get_user_by_id",
            return_value={"id": user_id, "role": "student"},
        ):
            logout_response = self.client.post("/auth/logout", headers=headers)

        self.assertEqual(logout_response.status_code, 200)
        response = self.client.get(
            "/api/ai/submission-chats/revoked-chat",
            headers=headers,
        )

        self.assertEqual(response.status_code, 401)

    def test_revocation_store_removes_expired_entries(self):
        store = TokenRevocationStore()
        token = "opaque-test-token"

        store.revoke(token, expires_at=20, now=10)
        self.assertTrue(store.is_revoked(token, now=19))
        self.assertFalse(store.is_revoked(token, now=20))
        self.assertEqual(store._expires_at_by_digest, {})


if __name__ == "__main__":
    unittest.main()
