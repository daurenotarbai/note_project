from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Note:
    """Note domain entity."""

    id: UUID
    user_id: UUID
    title: str
    content: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime
