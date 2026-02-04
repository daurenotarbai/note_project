from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from src.api.dependencies import CurrentUserIdDep, get_rpc_client
from src.api.exceptions import NotFoundError
from src.api.v1.schemas import (
    NoteCreate,
    NoteResponse,
    NoteUpdate,
    PaginatedNotesResponse,
)
from src.infrastructure.messaging import RPCClient, RPCRequest
from src.infrastructure.messaging.rpc_client import RPCError

router = APIRouter(prefix="/notes", tags=["notes"])

RPCClientDep = Annotated[RPCClient, Depends(get_rpc_client)]


def _parse_note_response(data: dict) -> NoteResponse:
    """Parse note data from RPC response."""
    return NoteResponse(
        id=UUID(data["id"]),
        user_id=UUID(data["user_id"]),
        title=data["title"],
        content=data["content"],
        is_archived=data["is_archived"],
        created_at=datetime.fromisoformat(data["created_at"]),
        updated_at=datetime.fromisoformat(data["updated_at"]),
    )


@router.post(
    "",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create note",
)
async def create_note(
    request: NoteCreate,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> NoteResponse:
    """Create a new note."""
    rpc_request = RPCRequest(
        action="note.create",
        user_id=user_id,
        payload={
            "title": request.title,
            "content": request.content,
        },
    )

    data = await rpc_client.call(rpc_request)
    return _parse_note_response(data)


@router.get(
    "",
    response_model=PaginatedNotesResponse,
    summary="List notes",
)
async def list_notes(
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
    search: str | None = Query(default=None, max_length=200),
    is_archived: bool | None = Query(default=None),
    created_after: datetime | None = Query(default=None),
    created_before: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="created_at", pattern="^(created_at|updated_at|title)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> PaginatedNotesResponse:
    """Get paginated list of notes with optional filters."""
    payload = {
        "page": page,
        "per_page": per_page,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }

    if search is not None:
        payload["search"] = search
    if is_archived is not None:
        payload["is_archived"] = is_archived
    if created_after is not None:
        payload["created_after"] = created_after.isoformat()
    if created_before is not None:
        payload["created_before"] = created_before.isoformat()

    rpc_request = RPCRequest(
        action="note.list",
        user_id=user_id,
        payload=payload,
    )

    data = await rpc_client.call(rpc_request)

    return PaginatedNotesResponse(
        items=[_parse_note_response(item) for item in data["items"]],
        total=data["total"],
        page=data["page"],
        per_page=data["per_page"],
        total_pages=data["total_pages"],
    )


@router.get(
    "/{note_id}",
    response_model=NoteResponse,
    summary="Get note",
)
async def get_note(
    note_id: UUID,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> NoteResponse:
    """Get note by ID."""
    rpc_request = RPCRequest(
        action="note.get",
        user_id=user_id,
        payload={"note_id": str(note_id)},
    )

    try:
        data = await rpc_client.call(rpc_request)
        return _parse_note_response(data)
    except RPCError as e:
        if e.error_code == "HANDLER_ERROR" and "not found" in str(e).lower():
            raise NotFoundError("Note")
        raise


@router.patch(
    "/{note_id}",
    response_model=NoteResponse,
    summary="Update note",
)
async def update_note(
    note_id: UUID,
    request: NoteUpdate,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> NoteResponse:
    """Update note fields."""
    payload = {"note_id": str(note_id)}

    if request.title is not None:
        payload["title"] = request.title
    if request.content is not None:
        payload["content"] = request.content

    rpc_request = RPCRequest(
        action="note.update",
        user_id=user_id,
        payload=payload,
    )

    try:
        data = await rpc_client.call(rpc_request)
        return _parse_note_response(data)
    except RPCError as e:
        if e.error_code == "HANDLER_ERROR" and "not found" in str(e).lower():
            raise NotFoundError("Note")
        raise


@router.post(
    "/{note_id}/archive",
    response_model=NoteResponse,
    summary="Archive note",
)
async def archive_note(
    note_id: UUID,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> NoteResponse:
    """Archive a note."""
    rpc_request = RPCRequest(
        action="note.archive",
        user_id=user_id,
        payload={"note_id": str(note_id)},
    )

    try:
        data = await rpc_client.call(rpc_request)
        return _parse_note_response(data)
    except RPCError as e:
        if e.error_code == "HANDLER_ERROR" and "not found" in str(e).lower():
            raise NotFoundError("Note")
        raise


@router.post(
    "/{note_id}/unarchive",
    response_model=NoteResponse,
    summary="Unarchive note",
)
async def unarchive_note(
    note_id: UUID,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> NoteResponse:
    """Unarchive a note."""
    rpc_request = RPCRequest(
        action="note.unarchive",
        user_id=user_id,
        payload={"note_id": str(note_id)},
    )

    try:
        data = await rpc_client.call(rpc_request)
        return _parse_note_response(data)
    except RPCError as e:
        if e.error_code == "HANDLER_ERROR" and "not found" in str(e).lower():
            raise NotFoundError("Note")
        raise


@router.delete(
    "/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete note",
)
async def delete_note(
    note_id: UUID,
    user_id: CurrentUserIdDep,
    rpc_client: RPCClientDep,
) -> None:
    """Delete a note."""
    rpc_request = RPCRequest(
        action="note.delete",
        user_id=user_id,
        payload={"note_id": str(note_id)},
    )

    try:
        await rpc_client.call(rpc_request)
    except RPCError as e:
        if e.error_code == "HANDLER_ERROR" and "not found" in str(e).lower():
            raise NotFoundError("Note")
        raise
