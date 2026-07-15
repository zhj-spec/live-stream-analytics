"""Dynamic system configuration stored in database."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base, TimestampMixin


class SystemConfig(Base, TimestampMixin):
    """Key-value system configuration that can be changed at runtime."""

    __tablename__ = "system_configs"

    key: Mapped[str] = mapped_column(
        String(128), primary_key=True,
    )
    value: Mapped[str] = mapped_column(
        Text, nullable=False, default="",
    )
    description: Mapped[str] = mapped_column(
        String(512), default="",
    )
    updated_by: Mapped[str] = mapped_column(
        String(36), default="",
    )
