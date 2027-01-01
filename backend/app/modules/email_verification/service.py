import logging
import secrets

from .schemas import EmailVerificationResult


logger = logging.getLogger(__name__)


def send_verification_email(email: str) -> EmailVerificationResult:
    """Generate a verification token without storing it or sending an email."""
    verification_token = secrets.token_urlsafe(32)
    logger.info(
        "Mock email verification token (simulation only): %s",
        verification_token,
    )
    return EmailVerificationResult(
        message="Verification email sent (simulation only)."
    )
