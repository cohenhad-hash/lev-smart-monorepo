from unittest.mock import Mock, patch

from app.auth.schemas import RegistrationRequest
from app.auth.service import register_user


def test_register_user_enables_two_factor_by_default():
    supabase_client = Mock()
    registration = RegistrationRequest(
        email="new-user@example.com",
        password="secure-password-123",
        fullName="New User",
    )

    with patch("app.auth.service._get_supabase_client", return_value=supabase_client):
        result = register_user(registration)

    inserted_user = (
        supabase_client.table.return_value.insert.call_args.args[0]
    )
    assert inserted_user["twoFactorEnabled"] is True
    assert result["twoFactorEnabled"] is True
