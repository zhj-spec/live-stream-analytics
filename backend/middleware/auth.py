"""JWT Bearer token authentication dependencies.

Extracts and validates JWT tokens from Authorization headers using FastAPI DI.
"""

import logging
from typing import Optional

from fastapi import Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.dependencies import get_db_session
from backend.core.security import decode_token
from backend.core.exceptions import (
    AuthenticationError, TokenInvalidError, AuthorizationError,
)
from backend.models.user import User

logger = logging.getLogger("backend.auth")

security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> Optional[User]:
    """FastAPI dependency: extract and validate current user from token.

    Returns None if no token provided (allows public endpoints).
    Raises AuthenticationError if token is invalid.
    """
    if not credentials:
        return None

    token = credentials.credentials
    payload = decode_token(token)

    if not payload:
        raise TokenInvalidError()

    if payload.get("type") != "access":
        raise TokenInvalidError(detail="Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise TokenInvalidError()

    result = await session.execute(
        select(User).where(User.id == user_id, User.is_active == True)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise AuthenticationError(detail="User not found or inactive")

    return user


async def require_auth(user: Optional[User] = Depends(get_current_user)) -> User:
    """Dependency: require authenticated user (raises 401 if not)."""
    if not user:
        raise AuthenticationError(detail="Authentication required")
    return user


async def require_admin(user: User = Depends(require_auth)) -> User:
    """Dependency: require admin role (raises 403 if not)."""
    if not user.is_admin:
        raise AuthorizationError(detail="Admin access required")
    return user
