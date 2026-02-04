from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from src.domain.entities import Note


@dataclass(frozen=True, slots=True)
class NoteFilters:
    """Filters for querying notes."""

    search: str | None = None
    is_archived: bool | None = None
    created_after: datetime | None = None
    created_before: datetime | None = None


@dataclass(frozen=True, slots=True)
class PaginationParams:
    """Pagination parameters."""

    page: int = 1
    per_page: int = 20
    sort_by: Literal["created_at", "updated_at", "title"] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"


@dataclass(frozen=True, slots=True)
class PaginatedResult:
    """Paginated result wrapper."""

    items: list[Note]
    total: int
    page: int
    per_page: int
    total_pages: int


class INoteRepository(ABC):
    """Abstract interface for note repository."""

    @abstractmethod
    async def create(self, user_id: UUID, title: str, content: str) -> Note:
        """Create a new note."""
        ...

    @abstractmethod
    async def get_by_id(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Get note by ID for specific user."""
        ...

    @abstractmethod
    async def get_list(
        self,
        user_id: UUID,
        filters: NoteFilters,
        pagination: PaginationParams,
    ) -> PaginatedResult:
        """Get paginated list of notes with filters."""
        ...

    @abstractmethod
    async def update(
        self,
        note_id: UUID,
        user_id: UUID,
        title: str | None = None,
        content: str | None = None,
    ) -> Note | None:
        """Update note fields."""
        ...

    @abstractmethod
    async def archive(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Archive a note."""
        ...

    @abstractmethod
    async def unarchive(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Unarchive a note."""
        ...

    @abstractmethod
    async def delete(self, note_id: UUID, user_id: UUID) -> bool:
        """Delete a note. Returns True if deleted."""
        ...
