"""Tests for notes functionality."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.notes.handlers import NoteHandlers, NoteNotFoundError
from src.infrastructure.database.repositories import NoteRepository, UserRepository
from src.infrastructure.messaging.schemas import RPCRequest
from src.infrastructure.security import JWTHandler, PasswordHasher


# ============================================================================
# Note Handlers Unit Tests
# ============================================================================


class TestNoteHandlers:
    """Tests for NoteHandlers."""

    @pytest.fixture
    def note_repo(self, db_session: AsyncSession) -> NoteRepository:
        """Create note repository."""
        return NoteRepository(db_session)

    @pytest.fixture
    def handlers(self, note_repo: NoteRepository) -> NoteHandlers:
        """Create note handlers."""
        return NoteHandlers(note_repo)

    @pytest.fixture
    async def test_user_id(
        self,
        db_session: AsyncSession,
        password_hasher: PasswordHasher,
    ):
        """Create test user and return ID."""
        user_repo = UserRepository(db_session)
        user = await user_repo.create(
            email="test@example.com",
            hashed_password=password_hasher.hash("testpassword"),
        )
        return user.id

    @pytest.mark.asyncio
    async def test_create_handler(
        self,
        handlers: NoteHandlers,
        test_user_id,
    ):
        """Test note.create handler."""
        request = RPCRequest(
            action="note.create",
            user_id=test_user_id,
            payload={
                "title": "Test Note",
                "content": "Test content",
            },
        )

        result = await handlers.create(request)

        assert result["title"] == "Test Note"
        assert result["content"] == "Test content"
        assert result["is_archived"] is False
        assert "id" in result

    @pytest.mark.asyncio
    async def test_get_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.get handler."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")

        request = RPCRequest(
            action="note.get",
            user_id=test_user_id,
            payload={"note_id": str(note.id)},
        )

        result = await handlers.get(request)

        assert result["id"] == str(note.id)
        assert result["title"] == "Test Note"

    @pytest.mark.asyncio
    async def test_get_handler_not_found(
        self,
        handlers: NoteHandlers,
        test_user_id,
    ):
        """Test note.get handler with non-existent note."""
        request = RPCRequest(
            action="note.get",
            user_id=test_user_id,
            payload={"note_id": str(uuid4())},
        )

        with pytest.raises(NoteNotFoundError):
            await handlers.get(request)

    @pytest.mark.asyncio
    async def test_list_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.list handler."""
        # Create notes
        await note_repo.create(test_user_id, "Note 1", "Content 1")
        await note_repo.create(test_user_id, "Note 2", "Content 2")

        request = RPCRequest(
            action="note.list",
            user_id=test_user_id,
            payload={
                "page": 1,
                "per_page": 10,
            },
        )

        result = await handlers.list(request)

        assert result["total"] == 2
        assert len(result["items"]) == 2

    @pytest.mark.asyncio
    async def test_list_handler_with_filters(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.list handler with search filter."""
        # Create notes
        await note_repo.create(test_user_id, "Python Guide", "Learn Python")
        await note_repo.create(test_user_id, "JS Guide", "Learn JavaScript")

        request = RPCRequest(
            action="note.list",
            user_id=test_user_id,
            payload={
                "search": "Python",
                "page": 1,
                "per_page": 10,
            },
        )

        result = await handlers.list(request)

        assert result["total"] == 1
        assert "Python" in result["items"][0]["title"]

    @pytest.mark.asyncio
    async def test_update_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.update handler."""
        # Create note
        note = await note_repo.create(test_user_id, "Original", "Content")

        request = RPCRequest(
            action="note.update",
            user_id=test_user_id,
            payload={
                "note_id": str(note.id),
                "title": "Updated Title",
            },
        )

        result = await handlers.update(request)

        assert result["title"] == "Updated Title"
        assert result["content"] == "Content"

    @pytest.mark.asyncio
    async def test_update_handler_not_found(
        self,
        handlers: NoteHandlers,
        test_user_id,
    ):
        """Test note.update handler with non-existent note."""
        request = RPCRequest(
            action="note.update",
            user_id=test_user_id,
            payload={
                "note_id": str(uuid4()),
                "title": "Updated",
            },
        )

        with pytest.raises(NoteNotFoundError):
            await handlers.update(request)

    @pytest.mark.asyncio
    async def test_archive_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.archive handler."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")

        request = RPCRequest(
            action="note.archive",
            user_id=test_user_id,
            payload={"note_id": str(note.id)},
        )

        result = await handlers.archive(request)

        assert result["is_archived"] is True

    @pytest.mark.asyncio
    async def test_unarchive_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.unarchive handler."""
        # Create and archive note
        note = await note_repo.create(test_user_id, "Test Note", "Content")
        await note_repo.archive(note.id, test_user_id)

        request = RPCRequest(
            action="note.unarchive",
            user_id=test_user_id,
            payload={"note_id": str(note.id)},
        )

        result = await handlers.unarchive(request)

        assert result["is_archived"] is False

    @pytest.mark.asyncio
    async def test_delete_handler(
        self,
        handlers: NoteHandlers,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test note.delete handler."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")

        request = RPCRequest(
            action="note.delete",
            user_id=test_user_id,
            payload={"note_id": str(note.id)},
        )

        result = await handlers.delete(request)

        assert result["deleted"] is True

        # Verify deleted
        get_request = RPCRequest(
            action="note.get",
            user_id=test_user_id,
            payload={"note_id": str(note.id)},
        )
        with pytest.raises(NoteNotFoundError):
            await handlers.get(get_request)

    @pytest.mark.asyncio
    async def test_delete_handler_not_found(
        self,
        handlers: NoteHandlers,
        test_user_id,
    ):
        """Test note.delete handler with non-existent note."""
        request = RPCRequest(
            action="note.delete",
            user_id=test_user_id,
            payload={"note_id": str(uuid4())},
        )

        with pytest.raises(NoteNotFoundError):
            await handlers.delete(request)


# ============================================================================
# Notes API Endpoint Tests
# ============================================================================


class TestNotesEndpoints:
    """Tests for notes API endpoints."""

    @pytest.fixture
    async def auth_headers(
        self,
        app_client: AsyncClient,
    ) -> dict[str, str]:
        """Register user and return auth headers."""
        # Register
        await app_client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "testpassword123",
            },
        )

        # Login
        response = await app_client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@example.com",
                "password": "testpassword123",
            },
        )
        tokens = response.json()

        return {"Authorization": f"Bearer {tokens['access_token']}"}

    @pytest.mark.asyncio
    async def test_create_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test POST /api/v1/notes."""
        # Setup mock response
        mock_rpc_client.call.return_value = {
            "id": str(uuid4()),
            "user_id": str(uuid4()),
            "title": "Test Note",
            "content": "Test content",
            "is_archived": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        response = await app_client.post(
            "/api/v1/notes",
            json={
                "title": "Test Note",
                "content": "Test content",
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Test Note"

        # Verify RPC was called
        mock_rpc_client.call.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_note_unauthorized(
        self,
        app_client: AsyncClient,
    ):
        """Test creating note without auth returns 401."""
        response = await app_client.post(
            "/api/v1/notes",
            json={
                "title": "Test Note",
                "content": "Test content",
            },
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_note_invalid_data(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
    ):
        """Test creating note with invalid data returns 422."""
        response = await app_client.post(
            "/api/v1/notes",
            json={
                "title": "",  # Empty title
                "content": "Test content",
            },
            headers=auth_headers,
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_list_notes_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test GET /api/v1/notes."""
        # Setup mock response
        mock_rpc_client.call.return_value = {
            "items": [
                {
                    "id": str(uuid4()),
                    "user_id": str(uuid4()),
                    "title": "Note 1",
                    "content": "Content 1",
                    "is_archived": False,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            ],
            "total": 1,
            "page": 1,
            "per_page": 20,
            "total_pages": 1,
        }

        response = await app_client.get(
            "/api/v1/notes",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1

    @pytest.mark.asyncio
    async def test_list_notes_with_filters(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test GET /api/v1/notes with query parameters."""
        mock_rpc_client.call.return_value = {
            "items": [],
            "total": 0,
            "page": 1,
            "per_page": 10,
            "total_pages": 0,
        }

        response = await app_client.get(
            "/api/v1/notes",
            params={
                "search": "python",
                "is_archived": False,
                "page": 1,
                "per_page": 10,
                "sort_by": "title",
                "sort_order": "asc",
            },
            headers=auth_headers,
        )

        assert response.status_code == 200

        # Verify RPC was called with correct payload
        call_args = mock_rpc_client.call.call_args[0][0]
        assert call_args.payload["search"] == "python"
        assert call_args.payload["is_archived"] is False
        assert call_args.payload["sort_by"] == "title"

    @pytest.mark.asyncio
    async def test_get_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test GET /api/v1/notes/{id}."""
        note_id = uuid4()
        mock_rpc_client.call.return_value = {
            "id": str(note_id),
            "user_id": str(uuid4()),
            "title": "Test Note",
            "content": "Content",
            "is_archived": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        response = await app_client.get(
            f"/api/v1/notes/{note_id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(note_id)

    @pytest.mark.asyncio
    async def test_update_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test PATCH /api/v1/notes/{id}."""
        note_id = uuid4()
        mock_rpc_client.call.return_value = {
            "id": str(note_id),
            "user_id": str(uuid4()),
            "title": "Updated Title",
            "content": "Content",
            "is_archived": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        response = await app_client.patch(
            f"/api/v1/notes/{note_id}",
            json={"title": "Updated Title"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Updated Title"

    @pytest.mark.asyncio
    async def test_archive_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test POST /api/v1/notes/{id}/archive."""
        note_id = uuid4()
        mock_rpc_client.call.return_value = {
            "id": str(note_id),
            "user_id": str(uuid4()),
            "title": "Test Note",
            "content": "Content",
            "is_archived": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        response = await app_client.post(
            f"/api/v1/notes/{note_id}/archive",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["is_archived"] is True

    @pytest.mark.asyncio
    async def test_unarchive_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test POST /api/v1/notes/{id}/unarchive."""
        note_id = uuid4()
        mock_rpc_client.call.return_value = {
            "id": str(note_id),
            "user_id": str(uuid4()),
            "title": "Test Note",
            "content": "Content",
            "is_archived": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        response = await app_client.post(
            f"/api/v1/notes/{note_id}/unarchive",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["is_archived"] is False

    @pytest.mark.asyncio
    async def test_delete_note_endpoint(
        self,
        app_client: AsyncClient,
        auth_headers: dict,
        mock_rpc_client: AsyncMock,
    ):
        """Test DELETE /api/v1/notes/{id}."""
        note_id = uuid4()
        mock_rpc_client.call.return_value = {"deleted": True}

        response = await app_client.delete(
            f"/api/v1/notes/{note_id}",
            headers=auth_headers,
        )

        assert response.status_code == 204


# ============================================================================
# Security Unit Tests
# ============================================================================


class TestPasswordHasher:
    """Tests for PasswordHasher."""

    def test_hash_and_verify(self, password_hasher: PasswordHasher):
        """Test password hashing and verification."""
        password = "testpassword123"
        hashed = password_hasher.hash(password)

        assert hashed != password
        assert password_hasher.verify(password, hashed) is True
        assert password_hasher.verify("wrongpassword", hashed) is False

    def test_hash_uniqueness(self, password_hasher: PasswordHasher):
        """Test that same password produces different hashes."""
        password = "testpassword123"
        hash1 = password_hasher.hash(password)
        hash2 = password_hasher.hash(password)

        assert hash1 != hash2
        # But both should verify
        assert password_hasher.verify(password, hash1) is True
        assert password_hasher.verify(password, hash2) is True

    def test_hash_token(self, password_hasher: PasswordHasher):
        """Test token hashing."""
        token = "test_token_123"
        hash1 = password_hasher.hash_token(token)
        hash2 = password_hasher.hash_token(token)

        # SHA-256 is deterministic
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex


class TestJWTHandler:
    """Tests for JWTHandler."""

    def test_create_and_decode_access_token(self, jwt_handler: JWTHandler):
        """Test access token creation and decoding."""
        user_id = uuid4()
        token = jwt_handler.create_access_token(user_id)

        payload = jwt_handler.decode_token(token)

        assert payload is not None
        assert payload.sub == user_id
        assert payload.type == "access"

    def test_create_and_decode_refresh_token(self, jwt_handler: JWTHandler):
        """Test refresh token creation and decoding."""
        user_id = uuid4()
        jti = "test_jti_123"
        token, expires_at = jwt_handler.create_refresh_token(user_id, jti)

        payload = jwt_handler.decode_token(token)

        assert payload is not None
        assert payload.sub == user_id
        assert payload.type == "refresh"
        assert payload.jti == jti

    def test_decode_invalid_token(self, jwt_handler: JWTHandler):
        """Test decoding invalid token returns None."""
        payload = jwt_handler.decode_token("invalid_token")
        assert payload is None

    def test_decode_tampered_token(self, jwt_handler: JWTHandler):
        """Test decoding tampered token returns None."""
        user_id = uuid4()
        token = jwt_handler.create_access_token(user_id)

        # Tamper with token
        tampered = token[:-5] + "xxxxx"

        payload = jwt_handler.decode_token(tampered)
        assert payload is None
