import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.auth import service
from app.modules.auth.router import router
from app.modules.auth.schemas import UserSummary


class AuthTwoFactorSecurityTests(unittest.TestCase):
    user_id = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
    email = "student@example.com"

    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.user = UserSummary(id=self.user_id, email=self.email)

    def _pending_otp(self):
        return service._PendingOtp(
            code="123456",
            expires_at=time.monotonic() + service.OTP_TTL_SECONDS,
            user=self.user,
        )

    def _verify(self, email, code):
        return self.client.post(
            "/api/auth/2fa/verify",
            json={"email": email, "code": code},
        )

    def test_pending_otp_cannot_be_used_with_another_email(self):
        normalized_email = self.email.strip().lower()
        with patch.dict(
            service._pending_otps,
            {normalized_email: self._pending_otp()},
            clear=True,
        ), patch("app.modules.auth.router.create_access_token") as create_token:
            response = self._verify("other@example.com", "123456")

            self.assertEqual(response.status_code, 401)
            self.assertIn(normalized_email, service._pending_otps)
            create_token.assert_not_called()

    def test_repeated_wrong_codes_do_not_issue_token_or_consume_pending_otp(self):
        normalized_email = self.email.strip().lower()
        with patch.dict(
            service._pending_otps,
            {normalized_email: self._pending_otp()},
            clear=True,
        ), patch("app.modules.auth.router.create_access_token") as create_token:
            for _ in range(3):
                response = self._verify(self.email, "000000")
                self.assertEqual(response.status_code, 401)

            self.assertIn(normalized_email, service._pending_otps)
            create_token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
