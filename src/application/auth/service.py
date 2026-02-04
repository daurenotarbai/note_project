import secrets
from dataclasses import dataclass
from uuid import UUID

from src.domain.entities import User
from src.domain.interfaces import IUserRepository
from src.infrastructure.security import JWTHandler, PasswordHasher


class AuthError(Exception):
    """Base authentication error."""

    pass


class InvalidCredentialsError(AuthError):
    """Invalid email or password."""

    pass


class EmailAlreadyExistsError(AuthError):
    """Email already registered."""

    pass


class InvalidTokenError(AuthError):
    """Invalid or expired token."""

    pass


@dataclass(frozen=True, slots=True)
class TokenPair:
    """Access and refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthService:
    """Authentication service handling user registration and login."""

    def __init__(
        self,
        user_repo: IUserRepository,
        password_hasher: PasswordHasher,
        jwt_handler: JWTHandler,
    ) -> None:
        self._user_repo = user_repo
        self._password_hasher = password_hasher
        self._jwt_handler = jwt_handler

    async def register(self, email: str, password: str) -> User:
        """Register a new user."""
        # Check if email exists
        existing = await self._user_repo.get_by_email(email)
        if existing:
            raise EmailAlreadyExistsError("Email already registered")

        # Hash password and create user
        hashed_password = self._password_hasher.hash(password)
        user = await self._user_repo.create(email, hashed_password)
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        """Authenticate user and return tokens."""
        # Get user
        user = await self._user_repo.get_by_email(email)
        if not user:
            raise InvalidCredentialsError("Invalid email or password")

        # Verify password
        if not self._password_hasher.verify(password, user.hashed_password):
            raise InvalidCredentialsError("Invalid email or password")

        # Check if user is active
        if not user.is_active:
            raise InvalidCredentialsError("User account is disabled")

        # Generate tokens
        return await self._create_tokens(user.id)

    async def refresh(self, refresh_token: str) -> TokenPair:
        """Refresh access token using valid refresh token."""
        # Decode token
        payload = self._jwt_handler.decode_token(refresh_token)
        if not payload or payload.type != "refresh" or not payload.jti:
            raise InvalidTokenError("Invalid refresh token")

        # Verify token exists in database
        token_hash = self._password_hasher.hash_token(payload.jti)
        is_valid = await self._user_repo.get_refresh_token(payload.sub, token_hash)
        if not is_valid:
            raise InvalidTokenError("Refresh token revoked or expired")

        # Delete old refresh token
        await self._user_repo.delete_refresh_token(payload.sub, token_hash)

        # Generate new tokens
        return await self._create_tokens(payload.sub)

    async def logout(self, refresh_token: str) -> None:
        """Logout user by revoking refresh token."""
        payload = self._jwt_handler.decode_token(refresh_token)
        if not payload or payload.type != "refresh" or not payload.jti:
            return  # Token already invalid, nothing to do

        token_hash = self._password_hasher.hash_token(payload.jti)
        await self._user_repo.delete_refresh_token(payload.sub, token_hash)

    async def logout_all(self, user_id: UUID) -> None:
        """Logout user from all devices by revoking all refresh tokens."""
        await self._user_repo.delete_all_refresh_tokens(user_id)

    async def _create_tokens(self, user_id: UUID) -> TokenPair:
        """Create access and refresh token pair."""
        # Generate unique ID for refresh token
        jti = secrets.token_urlsafe(32)

        # Create tokens
        access_token = self._jwt_handler.create_access_token(user_id)
        refresh_token, expires_at = self._jwt_handler.create_refresh_token(user_id, jti)

        # Store refresh token hash
        token_hash = self._password_hasher.hash_token(jti)
        await self._user_repo.save_refresh_token(user_id, token_hash, expires_at)

        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    def validate_access_token(self, token: str) -> UUID | None:
        """Validate access token and return user_id if valid."""
        payload = self._jwt_handler.decode_token(token)
        if not payload or payload.type != "access":
            return None
        return payload.sub
