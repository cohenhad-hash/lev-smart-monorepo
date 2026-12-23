import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.auth import service
from app.modules.auth.router import router
from app.modules.auth.schemas import UserSummary


class AuthTwoFactorTokenGateTests(unittest.TestCase):
    user_id = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
    email = "student@example.com"

    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.user = UserSummary(id=self.user_id, email=self.email)

    def test_login_with_two_factor_returns_intermediate_response_without_token(self):
        with patch(
            "app.modules.auth.router.authenticate_user",
            new=AsyncMock(return_value=(self.user, True)),
        ), patch("app.modules.auth.router.create_access_token") as create_token:
            response = self.client.post(
                "/api/auth/login",
                json={"email": self.email, "password": "valid-password"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["requiresTwoFactor"])
        self.assertIsNone(response.json()["accessToken"])
        create_token.assert_not_called()

    def test_valid_otp_is_checked_before_access_token_is_created(self):
        calls = []

        def verify_code(email, code):
            calls.append("verify")
            return self.user

        def create_token(user_id, *, mfa_verified=False):
            calls.append("create_token")
            self.assertTrue(mfa_verified)
            return "signed-access-token"

        with patch(
            "app.modules.auth.router.verify_two_factor_code",
            side_effect=verify_code,
        ), patch(
            "app.modules.auth.router.create_access_token",
            side_effect=create_token,
        ):
            response = self.client.post(
                "/api/auth/2fa/verify",
                json={"email": self.email, "code": "123456"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ["verify", "create_token"])
        self.assertEqual(response.json()["accessToken"], "signed-access-token")

    def test_failed_otp_verification_returns_401_without_creating_token(self):
        failure_messages = ("Invalid 2FA code", "2FA code expired", "No pending 2FA code found")

        for message in failure_messages:
            with self.subTest(message=message), patch(
                "app.modules.auth.router.verify_two_factor_code",
                side_effect=ValueError(message),
            ), patch(
                "app.modules.auth.router.create_access_token"
            ) as create_token:
                response = self.client.post(
                    "/api/auth/2fa/verify",
                    json={"email": self.email, "code": "123456"},
                )

            self.assertEqual(response.status_code, 401)
            create_token.assert_not_called()

    def test_wrong_otp_is_rejected_without_consuming_the_pending_code(self):
        normalized_email = self.email.strip().lower()
        pending = service._PendingOtp(
            code="123456",
            expires_at=1000,
            user=self.user,
        )

        with patch.dict(
            service._pending_otps,
            {normalized_email: pending},
            clear=True,
        ), patch("app.modules.auth.service.time.monotonic", return_value=100):
            with self.assertRaisesRegex(ValueError, "Invalid 2FA code"):
                service.verify_two_factor_code(self.email, "000000")

            self.assertIn(normalized_email, service._pending_otps)

    def test_expired_otp_is_rejected_and_pending_code_is_removed(self):
        normalized_email = self.email.strip().lower()
        pending = service._PendingOtp(
            code="123456",
            expires_at=99,
            user=self.user,
        )

        with patch.dict(
            service._pending_otps,
            {normalized_email: pending},
            clear=True,
        ), patch("app.modules.auth.service.time.monotonic", return_value=100):
            with self.assertRaisesRegex(ValueError, "2FA code expired"):
                service.verify_two_factor_code(self.email, "123456")

            self.assertNotIn(normalized_email, service._pending_otps)

    def test_missing_pending_otp_is_rejected(self):
        with patch.dict(service._pending_otps, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "No pending 2FA code found"):
                service.verify_two_factor_code(self.email, "123456")

    def test_successfully_verified_otp_cannot_be_reused(self):
        normalized_email = self.email.strip().lower()
        pending = service._PendingOtp(
            code="123456",
            expires_at=1000,
            user=self.user,
        )

        with patch.dict(
            service._pending_otps,
            {normalized_email: pending},
            clear=True,
        ), patch("app.modules.auth.service.time.monotonic", return_value=100):
            self.assertEqual(
                service.verify_two_factor_code(self.email, "123456"),
                self.user,
            )
            self.assertNotIn(normalized_email, service._pending_otps)

            with self.assertRaisesRegex(ValueError, "No pending 2FA code found"):
                service.verify_two_factor_code(self.email, "123456")


if __name__ == "__main__":
    unittest.main()
