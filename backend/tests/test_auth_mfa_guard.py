import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.modules.auth.repository import AuthProviderUnavailableError
from app.modules.auth.security import create_access_token, get_current_user


USER_ID = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
JWT_SECRET = "test-only-secret-that-is-at-least-32-chars"


class AuthMfaGuardTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {"JWT_SECRET": JWT_SECRET})
        self.environment.start()
        self.addCleanup(self.environment.stop)

        app = FastAPI()

        @app.get("/protected")
        def protected_route(user=Depends(get_current_user)):
            return {"user_id": user["id"]}

        self.client = TestClient(app)

    def _request_with_token(self, token):
        return self.client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

    def _legacy_token(self):
        return jwt.encode(
            {
                "sub": USER_ID,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            JWT_SECRET,
            algorithm="HS256",
        )

    def test_password_only_token_is_rejected_when_current_user_requires_mfa(self):
        token = create_access_token(USER_ID, mfa_verified=False)
        with patch(
            "app.modules.auth.security.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student", "twoFactorEnabled": True},
        ):
            response = self._request_with_token(token)

        self.assertEqual(response.status_code, 401)

    def test_mfa_verified_token_passes_when_current_user_requires_mfa(self):
        token = create_access_token(USER_ID, mfa_verified=True)
        with patch(
            "app.modules.auth.security.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student", "twoFactorEnabled": True},
        ):
            response = self._request_with_token(token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"user_id": USER_ID})

    def test_legacy_token_remains_valid_when_current_user_has_mfa_disabled(self):
        token = self._legacy_token()
        with patch(
            "app.modules.auth.security.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student", "twoFactorEnabled": False},
        ):
            response = self._request_with_token(token)

        self.assertEqual(response.status_code, 200)

    def test_enabling_mfa_invalidates_legacy_password_only_token(self):
        token = self._legacy_token()
        with patch(
            "app.modules.auth.security.repository.get_user_by_id",
            return_value={"id": USER_ID, "role": "student", "twoFactorEnabled": True},
        ):
            response = self._request_with_token(token)

        self.assertEqual(response.status_code, 401)

    def test_missing_or_invalid_mfa_status_fails_closed(self):
        token = create_access_token(USER_ID, mfa_verified=True)
        for user in (
            {"id": USER_ID, "role": "student"},
            {"id": USER_ID, "role": "student", "twoFactorEnabled": "false"},
        ):
            with self.subTest(user=user), patch(
                "app.modules.auth.security.repository.get_user_by_id",
                return_value=user,
            ):
                response = self._request_with_token(token)

            self.assertEqual(response.status_code, 503)

    def test_database_failure_does_not_authorize_protected_route(self):
        token = create_access_token(USER_ID, mfa_verified=True)
        with patch(
            "app.modules.auth.security.repository.get_user_by_id",
            side_effect=AuthProviderUnavailableError("database unavailable"),
        ):
            response = self._request_with_token(token)

        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
