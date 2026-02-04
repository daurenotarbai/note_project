"""Tests for authentication functionality."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.auth.service import (
    AuthService,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    InvalidTokenError,
)
from src.infrastructure.database.repositories import UserRepository
from src.infrastructure.security import JWTHandler, PasswordHasher


# ============================================================================
# Auth Service Unit Tests
# ============================================================================


class TestAuthService:
    """Tests for AuthService."""

    @pytest.fixture
    def auth_service(
        self,
        db_session: AsyncSession,
        password_hasher: PasswordHasher,
        jwt_handler: JWTHandler,
    ) -> AuthService:
        """Create auth service with test dependencies."""
        user_repo = UserRepository(db_session)
        return AuthService(user_repo, password_hasher, jwt_handler)

    @pytest.mark.asyncio
    async def test_register_success(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test successful user registration."""
        user = await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        assert user.email == test_user_credentials["email"]
        assert user.is_active is True
        assert user.id is not None

    @pytest.mark.asyncio
    async def test_register_duplicate_email(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test registration with existing email fails."""
        # Register first user
        await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Try to register with same email
        with pytest.raises(EmailAlreadyExistsError):
            await auth_service.register(
                email=test_user_credentials["email"],
                password="differentpassword",
            )

    @pytest.mark.asyncio
    async def test_login_success(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test successful login."""
        # Register user first
        await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Login
        tokens = await auth_service.login(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        assert tokens.access_token is not None
        assert tokens.refresh_token is not None
        assert tokens.token_type == "bearer"

    @pytest.mark.asyncio
    async def test_login_invalid_email(
        self,
        auth_service: AuthService,
    ):
        """Test login with non-existent email fails."""
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(
                email="nonexistent@example.com",
                password="somepassword",
            )

    @pytest.mark.asyncio
    async def test_login_invalid_password(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test login with wrong password fails."""
        # Register user first
        await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Try to login with wrong password
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(
                email=test_user_credentials["email"],
                password="wrongpassword",
            )

    @pytest.mark.asyncio
    async def test_refresh_token_success(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test successful token refresh."""
        import asyncio

        # Register and login
        await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )
        tokens = await auth_service.login(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Small delay to ensure different timestamps
        await asyncio.sleep(0.1)

        # Refresh token
        new_tokens = await auth_service.refresh(tokens.refresh_token)

        assert new_tokens.access_token is not None
        assert new_tokens.refresh_token is not None
        # Refresh tokens should definitely be different (new jti)
        assert new_tokens.refresh_token != tokens.refresh_token

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(
        self,
        auth_service: AuthService,
    ):
        """Test refresh with invalid token fails."""
        with pytest.raises(InvalidTokenError):
            await auth_service.refresh("invalid_token")

    @pytest.mark.asyncio
    async def test_logout_success(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test successful logout."""
        # Register and login
        await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )
        tokens = await auth_service.login(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Logout
        await auth_service.logout(tokens.refresh_token)

        # Try to refresh with logged out token
        with pytest.raises(InvalidTokenError):
            await auth_service.refresh(tokens.refresh_token)

    @pytest.mark.asyncio
    async def test_validate_access_token(
        self,
        auth_service: AuthService,
        test_user_credentials: dict,
    ):
        """Test access token validation."""
        # Register and login
        user = await auth_service.register(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )
        tokens = await auth_service.login(
            email=test_user_credentials["email"],
            password=test_user_credentials["password"],
        )

        # Validate token
        user_id = auth_service.validate_access_token(tokens.access_token)
        assert user_id == user.id

    @pytest.mark.asyncio
    async def test_validate_invalid_access_token(
        self,
        auth_service: AuthService,
    ):
        """Test invalid access token returns None."""
        user_id = auth_service.validate_access_token("invalid_token")
        assert user_id is None


# ============================================================================
# Auth API Endpoint Tests
# ============================================================================


class TestAuthEndpoints:
    """Tests for auth API endpoints."""

    @pytest.mark.asyncio
    async def test_register_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test POST /api/v1/auth/register."""
        response = await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == test_user_credentials["email"]
        assert data["is_active"] is True
        assert "id" in data

    @pytest.mark.asyncio
    async def test_register_invalid_email(
        self,
        app_client: AsyncClient,
    ):
        """Test registration with invalid email fails."""
        response = await app_client.post(
            "/api/v1/auth/register",
            json={
                "email": "invalid-email",
                "password": "testpassword123",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_short_password(
        self,
        app_client: AsyncClient,
    ):
        """Test registration with short password fails."""
        response = await app_client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "short",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_duplicate_email_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test registration with duplicate email returns 409."""
        # Register first
        await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )

        # Try again
        response = await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )

        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_login_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test POST /api/v1/auth/login."""
        # Register first
        await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )

        # Login
        response = await app_client.post(
            "/api/v1/auth/login",
            json=test_user_credentials,
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_login_invalid_credentials_endpoint(
        self,
        app_client: AsyncClient,
    ):
        """Test login with invalid credentials returns 401."""
        response = await app_client.post(
            "/api/v1/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "wrongpassword",
            },
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test POST /api/v1/auth/refresh."""
        # Register and login
        await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )
        login_response = await app_client.post(
            "/api/v1/auth/login",
            json=test_user_credentials,
        )
        tokens = login_response.json()

        # Refresh
        response = await app_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    @pytest.mark.asyncio
    async def test_logout_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test POST /api/v1/auth/logout."""
        # Register and login
        await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )
        login_response = await app_client.post(
            "/api/v1/auth/login",
            json=test_user_credentials,
        )
        tokens = login_response.json()

        # Logout
        response = await app_client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": tokens["refresh_token"]},
        )

        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_me_endpoint(
        self,
        app_client: AsyncClient,
        test_user_credentials: dict,
    ):
        """Test GET /api/v1/auth/me."""
        # Register and login
        await app_client.post(
            "/api/v1/auth/register",
            json=test_user_credentials,
        )
        login_response = await app_client.post(
            "/api/v1/auth/login",
            json=test_user_credentials,
        )
        tokens = login_response.json()

        # Get current user
        response = await app_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user_credentials["email"]

    @pytest.mark.asyncio
    async def test_me_unauthorized(
        self,
        app_client: AsyncClient,
    ):
        """Test GET /api/v1/auth/me without token returns 401."""
        response = await app_client.get("/api/v1/auth/me")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_me_invalid_token(
        self,
        app_client: AsyncClient,
    ):
        """Test GET /api/v1/auth/me with invalid token returns 401."""
        response = await app_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )

        assert response.status_code == 401
