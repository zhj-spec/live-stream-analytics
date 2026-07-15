"""Admin management schemas."""

from typing import Optional

from pydantic import BaseModel, Field, EmailStr

from backend.schemas.common import PaginatedResponse


class UserCreateRequest(BaseModel):
    """Create a new user."""
    username: str = Field(min_length=3, max_length=64)
    email: str
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=128)
    role: str = Field(default="viewer", pattern="^(admin|analyst|viewer)$")


class UserUpdateRequest(BaseModel):
    """Update an existing user."""
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class UserListResponse(PaginatedResponse[dict]):
    """Paginated user list."""
    pass


class SystemHealthResponse(BaseModel):
    """System health overview."""
    services: list[dict] = Field(default_factory=list)
    overall_status: str = "healthy"
    kafka_lag: dict = Field(default_factory=dict)
    flink_jobs: list[dict] = Field(default_factory=list)
    server_resources: dict = Field(default_factory=dict)


class DataStatsResponse(BaseModel):
    """Data storage statistics."""
    tables: list[dict] = Field(default_factory=list)
    total_size_bytes: int = 0
    total_rows: int = 0


class AuditLogResponse(PaginatedResponse[dict]):
    """Paginated audit log."""
    pass
