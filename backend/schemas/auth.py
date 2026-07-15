"""Authentication-related Pydantic schemas."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """Login credentials."""
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    """Refresh token request."""
    refresh_token: str


class RegisterRequest(BaseModel):
    """User registration."""
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=128)


class TokenResponse(BaseModel):
    """JWT token pair response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900  # seconds


class UserResponse(BaseModel):
    """Public user info (no password)."""
    id: str
    username: str
    email: str
    full_name: str = ""
    role: str = "viewer"
    is_active: bool = True
    is_superuser: bool = False
    last_login_at: Optional[str] = None
    created_at: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    """Password change request."""
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)
