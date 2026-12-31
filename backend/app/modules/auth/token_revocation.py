"""Process-local revocation storage for short-lived application access tokens."""

import hashlib
import threading
import time


class TokenRevocationStore:
    def __init__(self) -> None:
        self._expires_at_by_digest: dict[str, float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _remove_expired(self, now: float) -> None:
        expired = [
            digest
            for digest, expires_at in self._expires_at_by_digest.items()
            if expires_at <= now
        ]
        for digest in expired:
            del self._expires_at_by_digest[digest]

    def revoke(self, token: str, expires_at: float, *, now: float | None = None) -> None:
        current_time = time.time() if now is None else now
        with self._lock:
            self._remove_expired(current_time)
            if expires_at > current_time:
                self._expires_at_by_digest[self._digest(token)] = expires_at

    def is_revoked(self, token: str, *, now: float | None = None) -> bool:
        current_time = time.time() if now is None else now
        with self._lock:
            self._remove_expired(current_time)
            return self._digest(token) in self._expires_at_by_digest


token_revocation_store = TokenRevocationStore()


def revoke_token(token: str, expires_at: float) -> None:
    token_revocation_store.revoke(token, expires_at)


def is_token_revoked(token: str) -> bool:
    return token_revocation_store.is_revoked(token)
