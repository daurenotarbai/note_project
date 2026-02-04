import math
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities import Note
from src.domain.interfaces.note_repository import (
    INoteRepository,
    NoteFilters,
    PaginatedResult,
    PaginationParams,
)
from src.infrastructure.database.models import NoteModel


class NoteRepository(INoteRepository):
    """PostgreSQL implementation of note repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: NoteModel) -> Note:
        """Convert ORM model to domain entity."""
        return Note(
            id=model.id,
            user_id=model.user_id,
            title=model.title,
            content=model.content,
            is_archived=model.is_archived,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _apply_filters(self, stmt, user_id: UUID, filters: NoteFilters):
        """Apply filters to query."""
        stmt = stmt.where(NoteModel.user_id == user_id)

        if filters.is_archived is not None:
            stmt = stmt.where(NoteModel.is_archived == filters.is_archived)

        if filters.search:
            search_term = f"%{filters.search}%"
            stmt = stmt.where(
                or_(
                    NoteModel.title.ilike(search_term),
                    NoteModel.content.ilike(search_term),
                )
            )

        if filters.created_after:
            stmt = stmt.where(NoteModel.created_at >= filters.created_after)

        if filters.created_before:
            stmt = stmt.where(NoteModel.created_at <= filters.created_before)

        return stmt

    def _apply_sorting(self, stmt, pagination: PaginationParams):
        """Apply sorting to query."""
        sort_column = getattr(NoteModel, pagination.sort_by)
        if pagination.sort_order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())
        return stmt

    async def create(self, user_id: UUID, title: str, content: str) -> Note:
        """Create a new note."""
        model = NoteModel(
            user_id=user_id,
            title=title,
            content=content,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return self._to_entity(model)

    async def get_by_id(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Get note by ID for specific user."""
        stmt = select(NoteModel).where(
            NoteModel.id == note_id,
            NoteModel.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_list(
        self,
        user_id: UUID,
        filters: NoteFilters,
        pagination: PaginationParams,
    ) -> PaginatedResult:
        """Get paginated list of notes with filters."""
        # Count total
        count_stmt = select(func.count(NoteModel.id))
        count_stmt = self._apply_filters(count_stmt, user_id, filters)
        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar_one()

        # Get items
        stmt = select(NoteModel)
        stmt = self._apply_filters(stmt, user_id, filters)
        stmt = self._apply_sorting(stmt, pagination)

        offset = (pagination.page - 1) * pagination.per_page
        stmt = stmt.offset(offset).limit(pagination.per_page)

        result = await self._session.execute(stmt)
        models = result.scalars().all()

        return PaginatedResult(
            items=[self._to_entity(m) for m in models],
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            total_pages=math.ceil(total / pagination.per_page) if total > 0 else 0,
        )

    async def update(
        self,
        note_id: UUID,
        user_id: UUID,
        title: str | None = None,
        content: str | None = None,
    ) -> Note | None:
        """Update note fields."""
        # Build update values
        values = {}
        if title is not None:
            values["title"] = title
        if content is not None:
            values["content"] = content

        if not values:
            # Nothing to update, just return the note
            return await self.get_by_id(note_id, user_id)

        stmt = (
            update(NoteModel)
            .where(NoteModel.id == note_id, NoteModel.user_id == user_id)
            .values(**values)
            .returning(NoteModel)
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def archive(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Archive a note."""
        stmt = (
            update(NoteModel)
            .where(NoteModel.id == note_id, NoteModel.user_id == user_id)
            .values(is_archived=True)
            .returning(NoteModel)
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def unarchive(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Unarchive a note."""
        stmt = (
            update(NoteModel)
            .where(NoteModel.id == note_id, NoteModel.user_id == user_id)
            .values(is_archived=False)
            .returning(NoteModel)
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def delete(self, note_id: UUID, user_id: UUID) -> bool:
        """Delete a note. Returns True if deleted."""
        stmt = delete(NoteModel).where(
            NoteModel.id == note_id,
            NoteModel.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.rowcount > 0
