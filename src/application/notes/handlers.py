from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import UUID

from src.domain.interfaces.note_repository import (
    INoteRepository,
    NoteFilters,
    PaginationParams,
)
from src.infrastructure.messaging.schemas import RPCRequest


class NoteNotFoundError(Exception):
    """Note not found error."""

    pass


class NoteHandlers:
    """Handlers for note-related RPC requests."""

    def __init__(self, note_repo: INoteRepository) -> None:
        self._note_repo = note_repo

    def _serialize_note(self, note) -> dict[str, Any]:
        """Serialize note entity to dict for JSON response."""
        return {
            "id": str(note.id),
            "user_id": str(note.user_id),
            "title": note.title,
            "content": note.content,
            "is_archived": note.is_archived,
            "created_at": note.created_at.isoformat(),
            "updated_at": note.updated_at.isoformat(),
        }

    async def create(self, request: RPCRequest) -> dict[str, Any]:
        """Create a new note."""
        payload = request.payload
        note = await self._note_repo.create(
            user_id=request.user_id,
            title=payload["title"],
            content=payload.get("content", ""),
        )
        return self._serialize_note(note)

    async def get(self, request: RPCRequest) -> dict[str, Any]:
        """Get note by ID."""
        note_id = UUID(request.payload["note_id"])
        note = await self._note_repo.get_by_id(note_id, request.user_id)

        if not note:
            raise NoteNotFoundError("Note not found")

        return self._serialize_note(note)

    async def list(self, request: RPCRequest) -> dict[str, Any]:
        """Get paginated list of notes."""
        payload = request.payload

        # Build filters
        filters = NoteFilters(
            search=payload.get("search"),
            is_archived=payload.get("is_archived"),
            created_after=(
                datetime.fromisoformat(payload["created_after"])
                if payload.get("created_after")
                else None
            ),
            created_before=(
                datetime.fromisoformat(payload["created_before"])
                if payload.get("created_before")
                else None
            ),
        )

        # Build pagination
        pagination = PaginationParams(
            page=payload.get("page", 1),
            per_page=payload.get("per_page", 20),
            sort_by=payload.get("sort_by", "created_at"),
            sort_order=payload.get("sort_order", "desc"),
        )

        result = await self._note_repo.get_list(request.user_id, filters, pagination)

        return {
            "items": [self._serialize_note(note) for note in result.items],
            "total": result.total,
            "page": result.page,
            "per_page": result.per_page,
            "total_pages": result.total_pages,
        }

    async def update(self, request: RPCRequest) -> dict[str, Any]:
        """Update note."""
        payload = request.payload
        note_id = UUID(payload["note_id"])

        note = await self._note_repo.update(
            note_id=note_id,
            user_id=request.user_id,
            title=payload.get("title"),
            content=payload.get("content"),
        )

        if not note:
            raise NoteNotFoundError("Note not found")

        return self._serialize_note(note)

    async def archive(self, request: RPCRequest) -> dict[str, Any]:
        """Archive a note."""
        note_id = UUID(request.payload["note_id"])
        note = await self._note_repo.archive(note_id, request.user_id)

        if not note:
            raise NoteNotFoundError("Note not found")

        return self._serialize_note(note)

    async def unarchive(self, request: RPCRequest) -> dict[str, Any]:
        """Unarchive a note."""
        note_id = UUID(request.payload["note_id"])
        note = await self._note_repo.unarchive(note_id, request.user_id)

        if not note:
            raise NoteNotFoundError("Note not found")

        return self._serialize_note(note)

    async def delete(self, request: RPCRequest) -> dict[str, Any]:
        """Delete a note."""
        note_id = UUID(request.payload["note_id"])
        deleted = await self._note_repo.delete(note_id, request.user_id)

        if not deleted:
            raise NoteNotFoundError("Note not found")

        return {"deleted": True}
