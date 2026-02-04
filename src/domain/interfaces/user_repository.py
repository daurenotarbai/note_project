from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.entities import User


class IUserRepository(ABC):
    """Abstract interface for user repository."""

    @abstractmethod
    async def create(self, email: str, hashed_password: str) -> User:
        """Create a new user."""
        ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID) -> User | None:
        """Get user by ID."""
        ...

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        """Get user by email."""
        ...

    @abstractmethod
    async def save_refresh_token(
        self, user_id: UUID, token_hash: str, expires_at: datetime
    ) -> None:
        """Save refresh token for user."""
        ...

    @abstractmethod
    async def get_refresh_token(self, user_id: UUID, token_hash: str) -> bool:
        """Check if refresh token exists and is valid."""
        ...

    @abstractmethod
    async def delete_refresh_token(self, user_id: UUID, token_hash: str) -> None:
        """Delete refresh token."""
        ...

    @abstractmethod
    async def delete_all_refresh_tokens(self, user_id: UUID) -> None:
        """Delete all refresh tokens for user."""
        ...
