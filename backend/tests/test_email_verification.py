import unittest
from unittest.mock import patch

from app.modules.email_verification.service import send_verification_email


class EmailVerificationServiceTest(unittest.TestCase):
    @patch(
        "app.modules.email_verification.service.secrets.token_urlsafe",
        return_value="test-verification-token",
    )
    def test_generates_token_logs_it_and_returns_simulated_success(
        self,
        token_urlsafe,
    ) -> None:
        with self.assertLogs(
            "app.modules.email_verification.service",
            level="INFO",
        ) as captured_logs:
            result = send_verification_email("person@example.com")

        token_urlsafe.assert_called_once_with(32)
        self.assertIn("test-verification-token", captured_logs.output[0])
        self.assertIn("simulation only", captured_logs.output[0])
        self.assertEqual(
            result.message,
            "Verification email sent (simulation only).",
        )
        self.assertNotIn("test-verification-token", result.model_dump().values())
