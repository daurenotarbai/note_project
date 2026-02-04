import asyncio
import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Set test environment variables BEFORE importing app modules
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-testing-only")

from src.domain.entities import User
from src.infrastructure.database.models import Base
from src.infrastructure.security import JWTHandler, PasswordHasher


# ============================================================================
# Event Loop
# ============================================================================


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ============================================================================
# Database Fixtures
# ============================================================================


@pytest_asyncio.fixture
async def db_engine():
    """Create test database engine with SQLite."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create test database session."""
    session_factory = async_sessionmaker(
        db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with session_factory() as session:
        yield session


# ============================================================================
# Security Fixtures
# ============================================================================


@pytest.fixture
def password_hasher() -> PasswordHasher:
    """Get password hasher instance."""
    return PasswordHasher()


@pytest.fixture
def jwt_handler() -> JWTHandler:
    """Get JWT handler instance."""
    return JWTHandler()


# ============================================================================
# Mock Fixtures
# ============================================================================


@pytest.fixture
def mock_rpc_client() -> AsyncMock:
    """Create mock RPC client."""
    client = AsyncMock()
    client.call = AsyncMock()
    client.setup = AsyncMock()
    client.close = AsyncMock()
    return client


@pytest.fixture
def test_user(password_hasher: PasswordHasher) -> User:
    """Create test user entity."""
    from datetime import datetime, timezone

    return User(
        id=uuid4(),
        email="test@example.com",
        hashed_password=password_hasher.hash("testpassword123"),
        created_at=datetime.now(timezone.utc),
        is_active=True,
    )


@pytest.fixture
def test_user_credentials() -> dict[str, str]:
    """Test user credentials."""
    return {
        "email": "test@example.com",
        "password": "testpassword123",
    }


# ============================================================================
# FastAPI Test Client
# ============================================================================


@pytest_asyncio.fixture
async def app_client(
    db_session: AsyncSession,
    mock_rpc_client: AsyncMock,
) -> AsyncGenerator[AsyncClient, None]:
    """Create FastAPI test client with mocked dependencies."""
    from fastapi import FastAPI

    from src.api.dependencies import get_db_session, get_rpc_client
    from src.api.exceptions import auth_exception_handler
    from src.api.v1.router import router
    from src.application.auth.service import AuthError

    # Create test app
    app = FastAPI()
    app.include_router(router)
    app.add_exception_handler(AuthError, auth_exception_handler)

    # Override dependencies
    async def override_get_session():
        yield db_session

    def override_get_rpc_client():
        return mock_rpc_client

    app.dependency_overrides[get_db_session] = override_get_session
    app.dependency_overrides[get_rpc_client] = override_get_rpc_client

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client
