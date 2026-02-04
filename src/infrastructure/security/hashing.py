import hashlib

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import VerifyMismatchError


class PasswordHasher:
    """Password hashing using Argon2id algorithm."""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher(
            time_cost=2,
            memory_cost=65536,
            parallelism=1,
            hash_len=32,
            salt_len=16,
        )

    def hash(self, password: str) -> str:
        """Hash a password using Argon2id."""
        return self._hasher.hash(password)

    def verify(self, password: str, hashed: str) -> bool:
        """Verify password against hash. Returns True if valid."""
        try:
            self._hasher.verify(hashed, password)
            return True
        except VerifyMismatchError:
            return False

    def needs_rehash(self, hashed: str) -> bool:
        """Check if password needs rehashing due to parameter changes."""
        return self._hasher.check_needs_rehash(hashed)

    @staticmethod
    def hash_token(token: str) -> str:
        """Create SHA-256 hash of a token for storage."""
        return hashlib.sha256(token.encode()).hexdigest()
