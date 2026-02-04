from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class User:
    """User domain entity."""

    id: UUID
    email: str
    hashed_password: str
    created_at: datetime
    is_active: bool = True
