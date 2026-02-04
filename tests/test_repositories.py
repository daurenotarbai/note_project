"""Tests for repository implementations."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.interfaces.note_repository import NoteFilters, PaginationParams
from src.infrastructure.database.repositories import NoteRepository, UserRepository
from src.infrastructure.security import PasswordHasher


# ============================================================================
# User Repository Tests
# ============================================================================


class TestUserRepository:
    """Tests for UserRepository."""

    @pytest.fixture
    def user_repo(self, db_session: AsyncSession) -> UserRepository:
        """Create user repository with test session."""
        return UserRepository(db_session)

    @pytest.mark.asyncio
    async def test_create_user(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test creating a new user."""
        hashed_password = password_hasher.hash("testpassword")

        user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        assert user.email == "test@example.com"
        assert user.is_active is True
        assert user.id is not None
        assert user.created_at is not None

    @pytest.mark.asyncio
    async def test_get_by_id(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test getting user by ID."""
        # Create user
        hashed_password = password_hasher.hash("testpassword")
        created_user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        # Get by ID
        user = await user_repo.get_by_id(created_user.id)

        assert user is not None
        assert user.id == created_user.id
        assert user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(
        self,
        user_repo: UserRepository,
    ):
        """Test getting non-existent user returns None."""
        user = await user_repo.get_by_id(uuid4())
        assert user is None

    @pytest.mark.asyncio
    async def test_get_by_email(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test getting user by email."""
        # Create user
        hashed_password = password_hasher.hash("testpassword")
        await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        # Get by email
        user = await user_repo.get_by_email("test@example.com")

        assert user is not None
        assert user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_by_email_not_found(
        self,
        user_repo: UserRepository,
    ):
        """Test getting non-existent email returns None."""
        user = await user_repo.get_by_email("nonexistent@example.com")
        assert user is None

    @pytest.mark.asyncio
    async def test_save_and_get_refresh_token(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test saving and retrieving refresh token."""
        # Create user
        hashed_password = password_hasher.hash("testpassword")
        user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        # Save refresh token
        token_hash = "test_token_hash"
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        await user_repo.save_refresh_token(user.id, token_hash, expires_at)

        # Check token exists
        exists = await user_repo.get_refresh_token(user.id, token_hash)
        assert exists is True

    @pytest.mark.asyncio
    async def test_get_refresh_token_not_found(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test getting non-existent refresh token returns False."""
        # Create user
        hashed_password = password_hasher.hash("testpassword")
        user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        exists = await user_repo.get_refresh_token(user.id, "nonexistent_hash")
        assert exists is False

    @pytest.mark.asyncio
    async def test_delete_refresh_token(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test deleting refresh token."""
        # Create user and token
        hashed_password = password_hasher.hash("testpassword")
        user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )
        token_hash = "test_token_hash"
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        await user_repo.save_refresh_token(user.id, token_hash, expires_at)

        # Delete token
        await user_repo.delete_refresh_token(user.id, token_hash)

        # Check token deleted
        exists = await user_repo.get_refresh_token(user.id, token_hash)
        assert exists is False

    @pytest.mark.asyncio
    async def test_delete_all_refresh_tokens(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ):
        """Test deleting all refresh tokens for user."""
        # Create user and multiple tokens
        hashed_password = password_hasher.hash("testpassword")
        user = await user_repo.create(
            email="test@example.com",
            hashed_password=hashed_password,
        )

        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        await user_repo.save_refresh_token(user.id, "token1", expires_at)
        await user_repo.save_refresh_token(user.id, "token2", expires_at)

        # Delete all tokens
        await user_repo.delete_all_refresh_tokens(user.id)

        # Check all tokens deleted
        assert await user_repo.get_refresh_token(user.id, "token1") is False
        assert await user_repo.get_refresh_token(user.id, "token2") is False


# ============================================================================
# Note Repository Tests
# ============================================================================


class TestNoteRepository:
    """Tests for NoteRepository."""

    @pytest.fixture
    def note_repo(self, db_session: AsyncSession) -> NoteRepository:
        """Create note repository with test session."""
        return NoteRepository(db_session)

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
    async def test_create_note(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test creating a new note."""
        note = await note_repo.create(
            user_id=test_user_id,
            title="Test Note",
            content="Test content",
        )

        assert note.title == "Test Note"
        assert note.content == "Test content"
        assert note.user_id == test_user_id
        assert note.is_archived is False
        assert note.id is not None

    @pytest.mark.asyncio
    async def test_get_by_id(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test getting note by ID."""
        # Create note
        created_note = await note_repo.create(
            user_id=test_user_id,
            title="Test Note",
            content="Test content",
        )

        # Get by ID
        note = await note_repo.get_by_id(created_note.id, test_user_id)

        assert note is not None
        assert note.id == created_note.id
        assert note.title == "Test Note"

    @pytest.mark.asyncio
    async def test_get_by_id_wrong_user(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test getting note with wrong user ID returns None."""
        # Create note
        created_note = await note_repo.create(
            user_id=test_user_id,
            title="Test Note",
            content="Test content",
        )

        # Try to get with different user
        note = await note_repo.get_by_id(created_note.id, uuid4())
        assert note is None

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test getting non-existent note returns None."""
        note = await note_repo.get_by_id(uuid4(), test_user_id)
        assert note is None

    @pytest.mark.asyncio
    async def test_get_list_basic(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test getting list of notes."""
        # Create notes
        await note_repo.create(test_user_id, "Note 1", "Content 1")
        await note_repo.create(test_user_id, "Note 2", "Content 2")
        await note_repo.create(test_user_id, "Note 3", "Content 3")

        # Get list
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(),
            pagination=PaginationParams(),
        )

        assert result.total == 3
        assert len(result.items) == 3

    @pytest.mark.asyncio
    async def test_get_list_pagination(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test pagination."""
        # Create 5 notes
        for i in range(5):
            await note_repo.create(test_user_id, f"Note {i}", f"Content {i}")

        # Get page 1
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(),
            pagination=PaginationParams(page=1, per_page=2),
        )

        assert result.total == 5
        assert len(result.items) == 2
        assert result.page == 1
        assert result.total_pages == 3

        # Get page 2
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(),
            pagination=PaginationParams(page=2, per_page=2),
        )

        assert len(result.items) == 2
        assert result.page == 2

    @pytest.mark.asyncio
    async def test_get_list_filter_archived(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test filtering by archived status."""
        # Create notes
        note1 = await note_repo.create(test_user_id, "Note 1", "Content 1")
        await note_repo.create(test_user_id, "Note 2", "Content 2")
        await note_repo.archive(note1.id, test_user_id)

        # Get only archived
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(is_archived=True),
            pagination=PaginationParams(),
        )

        assert result.total == 1
        assert result.items[0].is_archived is True

        # Get only not archived
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(is_archived=False),
            pagination=PaginationParams(),
        )

        assert result.total == 1
        assert result.items[0].is_archived is False

    @pytest.mark.asyncio
    async def test_get_list_search(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test search filter."""
        # Create notes
        await note_repo.create(test_user_id, "Python Tutorial", "Learn Python")
        await note_repo.create(test_user_id, "JavaScript Guide", "Learn JS")
        await note_repo.create(test_user_id, "Database Design", "SQL basics")

        # Search in title
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(search="Python"),
            pagination=PaginationParams(),
        )

        assert result.total == 1
        assert "Python" in result.items[0].title

        # Search in content
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(search="Learn"),
            pagination=PaginationParams(),
        )

        assert result.total == 2

    @pytest.mark.asyncio
    async def test_get_list_sorting(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test sorting."""
        # Create notes
        await note_repo.create(test_user_id, "B Note", "Content")
        await note_repo.create(test_user_id, "A Note", "Content")
        await note_repo.create(test_user_id, "C Note", "Content")

        # Sort by title ascending
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(),
            pagination=PaginationParams(sort_by="title", sort_order="asc"),
        )

        assert result.items[0].title == "A Note"
        assert result.items[1].title == "B Note"
        assert result.items[2].title == "C Note"

        # Sort by title descending
        result = await note_repo.get_list(
            user_id=test_user_id,
            filters=NoteFilters(),
            pagination=PaginationParams(sort_by="title", sort_order="desc"),
        )

        assert result.items[0].title == "C Note"

    @pytest.mark.asyncio
    async def test_update_note(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test updating note."""
        # Create note
        note = await note_repo.create(test_user_id, "Original Title", "Original Content")

        # Update
        updated = await note_repo.update(
            note_id=note.id,
            user_id=test_user_id,
            title="Updated Title",
            content="Updated Content",
        )

        assert updated is not None
        assert updated.title == "Updated Title"
        assert updated.content == "Updated Content"

    @pytest.mark.asyncio
    async def test_update_note_partial(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test partial update."""
        # Create note
        note = await note_repo.create(test_user_id, "Original Title", "Original Content")

        # Update only title
        updated = await note_repo.update(
            note_id=note.id,
            user_id=test_user_id,
            title="Updated Title",
        )

        assert updated is not None
        assert updated.title == "Updated Title"
        assert updated.content == "Original Content"

    @pytest.mark.asyncio
    async def test_update_note_not_found(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test updating non-existent note returns None."""
        updated = await note_repo.update(
            note_id=uuid4(),
            user_id=test_user_id,
            title="Title",
        )
        assert updated is None

    @pytest.mark.asyncio
    async def test_archive_note(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test archiving note."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")
        assert note.is_archived is False

        # Archive
        archived = await note_repo.archive(note.id, test_user_id)

        assert archived is not None
        assert archived.is_archived is True

    @pytest.mark.asyncio
    async def test_unarchive_note(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test unarchiving note."""
        # Create and archive note
        note = await note_repo.create(test_user_id, "Test Note", "Content")
        await note_repo.archive(note.id, test_user_id)

        # Unarchive
        unarchived = await note_repo.unarchive(note.id, test_user_id)

        assert unarchived is not None
        assert unarchived.is_archived is False

    @pytest.mark.asyncio
    async def test_delete_note(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test deleting note."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")

        # Delete
        deleted = await note_repo.delete(note.id, test_user_id)
        assert deleted is True

        # Verify deleted
        result = await note_repo.get_by_id(note.id, test_user_id)
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_note_not_found(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test deleting non-existent note returns False."""
        deleted = await note_repo.delete(uuid4(), test_user_id)
        assert deleted is False

    @pytest.mark.asyncio
    async def test_delete_note_wrong_user(
        self,
        note_repo: NoteRepository,
        test_user_id,
    ):
        """Test deleting note with wrong user fails."""
        # Create note
        note = await note_repo.create(test_user_id, "Test Note", "Content")

        # Try to delete with different user
        deleted = await note_repo.delete(note.id, uuid4())
        assert deleted is False

        # Verify not deleted
        result = await note_repo.get_by_id(note.id, test_user_id)
        assert result is not None
