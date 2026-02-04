from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.exceptions import UnauthorizedError
from src.application.auth import AuthService
from src.domain.entities import User
from src.domain.interfaces import INoteRepository, IUserRepository
from src.infrastructure.database import get_session
from src.infrastructure.database.repositories import NoteRepository, UserRepository
from src.infrastructure.messaging import RPCClient
from src.infrastructure.security import JWTHandler, PasswordHasher

# Security scheme
security = HTTPBearer(auto_error=False)


# Session dependency
async def get_db_session() -> AsyncSession:
    """Get database session."""
    async for session in get_session():
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_db_session)]


# Repository dependencies
def get_user_repository(session: SessionDep) -> IUserRepository:
    """Get user repository instance."""
    return UserRepository(session)


def get_note_repository(session: SessionDep) -> INoteRepository:
    """Get note repository instance."""
    return NoteRepository(session)


UserRepoDep = Annotated[IUserRepository, Depends(get_user_repository)]
NoteRepoDep = Annotated[INoteRepository, Depends(get_note_repository)]


# Security dependencies
def get_password_hasher() -> PasswordHasher:
    """Get password hasher instance."""
    return PasswordHasher()


def get_jwt_handler() -> JWTHandler:
    """Get JWT handler instance."""
    return JWTHandler()


PasswordHasherDep = Annotated[PasswordHasher, Depends(get_password_hasher)]
JWTHandlerDep = Annotated[JWTHandler, Depends(get_jwt_handler)]


# Auth service dependency
def get_auth_service(
    user_repo: UserRepoDep,
    password_hasher: PasswordHasherDep,
    jwt_handler: JWTHandlerDep,
) -> AuthService:
    """Get auth service instance."""
    return AuthService(user_repo, password_hasher, jwt_handler)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


# Current user dependency
async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    user_repo: UserRepoDep,
    jwt_handler: JWTHandlerDep,
) -> User:
    """Get current authenticated user from JWT token."""
    if not credentials:
        raise UnauthorizedError()

    user_id = jwt_handler.decode_token(credentials.credentials)
    if not user_id:
        raise UnauthorizedError()

    # Extract user_id from payload
    payload = jwt_handler.decode_token(credentials.credentials)
    if not payload or payload.type != "access":
        raise UnauthorizedError()

    user = await user_repo.get_by_id(payload.sub)
    if not user or not user.is_active:
        raise UnauthorizedError()

    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


# User ID only dependency (for lighter operations)
async def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    jwt_handler: JWTHandlerDep,
) -> UUID:
    """Get current user ID from JWT token without DB lookup."""
    if not credentials:
        raise UnauthorizedError()

    payload = jwt_handler.decode_token(credentials.credentials)
    if not payload or payload.type != "access":
        raise UnauthorizedError()

    return payload.sub


CurrentUserIdDep = Annotated[UUID, Depends(get_current_user_id)]


# RPC Client dependency
def get_rpc_client() -> RPCClient:
    """Get RPC client from app state."""
    from src.main import get_app_rpc_client

    return get_app_rpc_client()


RPCClientDep = Annotated[RPCClient, Depends(get_rpc_client)]
