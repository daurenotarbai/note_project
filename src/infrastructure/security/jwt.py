from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from jose import JWTError, jwt

from src.config import get_settings


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """JWT token payload."""

    sub: UUID  # user_id
    exp: datetime
    type: Literal["access", "refresh"]
    jti: str | None = None  # JWT ID for refresh tokens


class JWTHandler:
    """JWT token handling."""

    def __init__(self) -> None:
        settings = get_settings()
        self._secret = settings.jwt_secret.get_secret_value()
        self._algorithm = settings.jwt_algorithm
        self._access_expire = timedelta(minutes=settings.access_token_expire_minutes)
        self._refresh_expire = timedelta(days=settings.refresh_token_expire_days)

    def create_access_token(self, user_id: UUID) -> str:
        """Create access token for user."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user_id),
            "exp": now + self._access_expire,
            "type": "access",
            "iat": now,
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def create_refresh_token(self, user_id: UUID, jti: str) -> tuple[str, datetime]:
        """Create refresh token for user. Returns (token, expires_at)."""
        now = datetime.now(timezone.utc)
        expires_at = now + self._refresh_expire
        payload = {
            "sub": str(user_id),
            "exp": expires_at,
            "type": "refresh",
            "jti": jti,
            "iat": now,
        }
        token = jwt.encode(payload, self._secret, algorithm=self._algorithm)
        return token, expires_at

    def decode_token(self, token: str) -> TokenPayload | None:
        """Decode and validate JWT token. Returns None if invalid."""
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._algorithm])
            return TokenPayload(
                sub=UUID(payload["sub"]),
                exp=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
                type=payload["type"],
                jti=payload.get("jti"),
            )
        except (JWTError, KeyError, ValueError):
            return None

    def get_refresh_expiry(self) -> timedelta:
        """Get refresh token expiry duration."""
        return self._refresh_expire
