from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NoteCreate(BaseModel):
    """Note creation request."""

    title: str = Field(min_length=1, max_length=500)
    content: str = Field(default="", max_length=50000)


class NoteUpdate(BaseModel):
    """Note update request."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    content: str | None = Field(default=None, max_length=50000)


class NoteResponse(BaseModel):
    """Note response schema."""

    id: UUID
    user_id: UUID
    title: str
    content: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NoteFiltersQuery(BaseModel):
    """Note filters query parameters."""

    search: str | None = Field(default=None, max_length=200)
    is_archived: bool | None = None
    created_after: datetime | None = None
    created_before: datetime | None = None


class PaginationQuery(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)
    sort_by: Literal["created_at", "updated_at", "title"] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"


class PaginatedNotesResponse(BaseModel):
    """Paginated notes response."""

    items: list[NoteResponse]
    total: int
    page: int
    per_page: int
    total_pages: int
