from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities import User
from src.domain.interfaces import IUserRepository
from src.infrastructure.database.models import RefreshTokenModel, UserModel


class UserRepository(IUserRepository):
    """PostgreSQL implementation of user repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: UserModel) -> User:
        """Convert ORM model to domain entity."""
        return User(
            id=model.id,
            email=model.email,
            hashed_password=model.hashed_password,
            created_at=model.created_at,
            is_active=model.is_active,
        )

    async def create(self, email: str, hashed_password: str) -> User:
        """Create a new user."""
        model = UserModel(
            email=email,
            hashed_password=hashed_password,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return self._to_entity(model)

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Get user by ID."""
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_email(self, email: str) -> User | None:
        """Get user by email."""
        stmt = select(UserModel).where(UserModel.email == email)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save_refresh_token(
        self,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> None:
        """Save refresh token for user."""
        model = RefreshTokenModel(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._session.add(model)
        await self._session.flush()

    async def get_refresh_token(self, user_id: UUID, token_hash: str) -> bool:
        """Check if refresh token exists and is valid."""
        stmt = select(RefreshTokenModel).where(
            RefreshTokenModel.user_id == user_id,
            RefreshTokenModel.token_hash == token_hash,
            RefreshTokenModel.expires_at > datetime.now(timezone.utc),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def delete_refresh_token(self, user_id: UUID, token_hash: str) -> None:
        """Delete refresh token."""
        stmt = delete(RefreshTokenModel).where(
            RefreshTokenModel.user_id == user_id,
            RefreshTokenModel.token_hash == token_hash,
        )
        await self._session.execute(stmt)

    async def delete_all_refresh_tokens(self, user_id: UUID) -> None:
        """Delete all refresh tokens for user."""
        stmt = delete(RefreshTokenModel).where(RefreshTokenModel.user_id == user_id)
        await self._session.execute(stmt)
