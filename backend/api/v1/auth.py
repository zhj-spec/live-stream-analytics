"""Authentication API endpoints."""

import logging
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.dependencies import get_db_session, get_user_service
from backend.services.user_service import UserService
from backend.schemas.auth import (
    LoginRequest, RefreshRequest, RegisterRequest,
    TokenResponse, UserResponse, ChangePasswordRequest,
)
from backend.core.security import (
    create_access_token, create_refresh_token, decode_token,
)
from backend.core.exceptions import (
    InvalidCredentialsError, TokenInvalidError, NotFoundError,
)
from backend.middleware.auth import require_auth
from backend.models.user import User

logger = logging.getLogger("backend.api.auth")
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    user_service: UserService = Depends(get_user_service),
):
    """Authenticate user and return JWT token pair."""
    user = await user_service.authenticate(body.username, body.password)

    if not user:
        raise InvalidCredentialsError()

    # Create tokens with role claim
    claims = {"role": user.role.value, "email": user.email}
    access_token = create_access_token(user.id, extra_claims=claims)
    refresh_token = create_refresh_token(user.id, extra_claims=claims)

    logger.info(f"User logged in: {user.username}")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=900,
    )


@router.post("/register", response_model=UserResponse)
async def register(
    body: RegisterRequest,
    user_service: UserService = Depends(get_user_service),
):
    """Register a new user account."""
    from backend.models.user import UserRole
    user = await user_service.create_user(
        username=body.username,
        email=str(body.email),
        password=body.password,
        full_name=body.full_name,
        role=UserRole.VIEWER,
    )
    return UserResponse(**user.to_dict())


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(body: RefreshRequest):
    """Obtain a new access token using a refresh token."""
    payload = decode_token(body.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise TokenInvalidError(detail="Invalid refresh token")

    user_id = payload.get("sub")
    claims = {
        "role": payload.get("role", "viewer"),
        "email": payload.get("email", ""),
    }
    access_token = create_access_token(user_id, extra_claims=claims)
    refresh_token = create_refresh_token(user_id, extra_claims=claims)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=900,
    )


@router.post("/logout")
async def logout(user: User = Depends(require_auth)):
    """Logout (client should discard tokens)."""
    logger.info(f"User logged out: {user.username}")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(user: User = Depends(require_auth)):
    """Get current authenticated user info."""
    return UserResponse(**user.to_dict())


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(require_auth),
    user_service: UserService = Depends(get_user_service),
):
    """Change current user's password."""
    await user_service.change_password(
        user.id, body.old_password, body.new_password,
    )
    return {"message": "Password changed successfully"}
