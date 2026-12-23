import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.modules.auth import repository
from app.modules.auth.repository import AuthProviderUnavailableError
from app.modules.auth.schemas import UserSummary
from app.modules.auth.service import authenticate_user


class AuthTwoFactorFlagTests(unittest.IsolatedAsyncioTestCase):
    user_id = "775e7264-4a90-4e8e-a5e6-62b8a5c2ac1c"
    email = "student@example.com"

    def _record(self, two_factor_enabled=True):
        return {
            "id": self.user_id,
            "email": self.email,
            "twoFactorEnabled": two_factor_enabled,
        }

    async def test_enabled_flag_requires_two_factor_and_generates_otp(self):
        user = UserSummary(id=self.user_id, email=self.email)
        with patch(
            "app.modules.auth.service.authenticate_credentials_in_db",
            new=AsyncMock(return_value=self._record(True)),
        ), patch(
            "app.modules.auth.service._generate_and_log_otp"
        ) as generate_otp:
            result_user, requires_two_factor = await authenticate_user(
                self.email,
                "password",
            )

        self.assertEqual(result_user, user)
        self.assertTrue(requires_two_factor)
        generate_otp.assert_called_once_with(user)

    async def test_disabled_flag_does_not_generate_otp(self):
        with patch(
            "app.modules.auth.service.authenticate_credentials_in_db",
            new=AsyncMock(return_value=self._record(False)),
        ), patch(
            "app.modules.auth.service._generate_and_log_otp"
        ) as generate_otp:
            result_user, requires_two_factor = await authenticate_user(
                self.email,
                "password",
            )

        self.assertEqual(result_user, UserSummary(id=self.user_id, email=self.email))
        self.assertFalse(requires_two_factor)
        generate_otp.assert_not_called()

    async def test_missing_or_non_boolean_flag_is_rejected(self):
        invalid_records = (
            {key: value for key, value in self._record().items() if key != "twoFactorEnabled"},
            self._record("false"),
            self._record(1),
            self._record(None),
        )

        for record in invalid_records:
            with self.subTest(record=record), patch(
                "app.modules.auth.service.authenticate_credentials_in_db",
                new=AsyncMock(return_value=record),
            ):
                with self.assertRaises(AuthProviderUnavailableError):
                    await authenticate_user(self.email, "password")

    async def test_repository_returns_boolean_flag_without_coercion(self):
        for flag in (True, False):
            user_record = {
                **self._record(flag),
                "passwordHash": "stored-hash",
                "isLocked": False,
            }
            client = Mock()
            (
                client.table.return_value.select.return_value.eq.return_value
                .limit.return_value.execute.return_value.data
            ) = [user_record]

            with self.subTest(flag=flag), patch.object(
                repository,
                "_get_supabase_client",
                return_value=client,
            ), patch.object(repository._password_hash, "verify", return_value=True):
                result = await repository.authenticate_credentials_in_db(
                    self.email,
                    "password",
                )

            self.assertIs(result["twoFactorEnabled"], flag)

    async def test_database_failure_raises_auth_provider_unavailable(self):
        client = Mock()
        (
            client.table.return_value.select.return_value.eq.return_value
            .limit.return_value.execute.side_effect
        ) = RuntimeError("database unavailable")

        with patch.object(repository, "_get_supabase_client", return_value=client):
            with self.assertRaises(AuthProviderUnavailableError):
                await repository.authenticate_credentials_in_db(
                    self.email,
                    "password",
                )


if __name__ == "__main__":
    unittest.main()
