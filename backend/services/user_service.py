"""User management service: CRUD, auth, password management."""

import logging
from datetime import datetime, timezone
from typing import Optional, Tuple

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.user import User, UserRole
from backend.core.security import hash_password, verify_password
from backend.core.exceptions import (
    InvalidCredentialsError,
    ConflictError,
    NotFoundError,
)

logger = logging.getLogger("backend.user_service")


class UserService:
    """User CRUD and authentication business logic."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """Verify credentials and return user if valid.

        Args:
            username: Username or email.
            password: Plain text password.

        Returns:
            User instance if authenticated, None otherwise.
        """
        # Allow login by username OR email
        result = await self.session.execute(
            select(User).where(
                or_(User.username == username, User.email == username),
                User.is_active == True,
            )
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            return None

        # Update last login time
        user.last_login_at = datetime.now(timezone.utc)
        await self.session.commit()

        return user

    async def create_user(
        self,
        username: str,
        email: str,
        password: str,
        full_name: str = "",
        role: UserRole = UserRole.VIEWER,
    ) -> User:
        """Create a new user account.

        Raises:
            ConflictError: If username or email already exists.
        """
        # Check uniqueness
        exists = await self.session.execute(
            select(User).where(
                or_(User.username == username, User.email == email)
            )
        )
        if exists.scalar_one_or_none():
            raise ConflictError(detail="Username or email already exists")

        user = User(
            username=username,
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            role=role,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)

        logger.info(f"User created: {username} (role={role.value})")
        return user

    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Fetch user by ID."""
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_users(
        self,
        page: int = 1,
        size: int = 20,
        search: str = "",
        role: Optional[str] = None,
    ) -> Tuple[list[User], int]:
        """Get paginated user list with optional search and role filter.

        Returns:
            Tuple of (users_list, total_count).
        """
        query = select(User)
        count_query = select(func.count(User.id))

        if search:
            search_filter = or_(
                User.username.contains(search),
                User.email.contains(search),
                User.full_name.contains(search),
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)

        if role:
            query = query.where(User.role == role)
            count_query = count_query.where(User.role == role)

        # Get total count
        total_result = await self.session.execute(count_query)
        total = total_result.scalar() or 0

        # Paginate
        offset = (page - 1) * size
        query = query.order_by(User.created_at.desc()).offset(offset).limit(size)
        result = await self.session.execute(query)
        users = list(result.scalars().all())

        return users, total

    async def update_user(self, user_id: str, **kwargs) -> User:
        """Update user fields.

        Args:
            user_id: User to update.
            **kwargs: Fields to update (email, full_name, role, is_active).

        Raises:
            NotFoundError: If user doesn't exist.
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            raise NotFoundError(detail=f"User {user_id} not found")

        for field, value in kwargs.items():
            if value is not None and hasattr(user, field):
                setattr(user, field, value)

        await self.session.commit()
        await self.session.refresh(user)

        logger.info(f"User updated: {user.username}")
        return user

    async def delete_user(self, user_id: str) -> None:
        """Soft-delete (deactivate) a user.

        Raises:
            NotFoundError: If user doesn't exist.
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            raise NotFoundError(detail=f"User {user_id} not found")

        user.is_active = False
        await self.session.commit()
        logger.info(f"User deactivated: {user.username}")

    async def change_password(
        self, user_id: str, old_password: str, new_password: str
    ) -> bool:
        """Change a user's password.

        Returns:
            True if changed successfully.

        Raises:
            InvalidCredentialsError: If old password doesn't match.
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            raise NotFoundError()

        if not verify_password(old_password, user.hashed_password):
            raise InvalidCredentialsError(detail="Current password is incorrect")

        user.hashed_password = hash_password(new_password)
        await self.session.commit()
        logger.info(f"Password changed for user: {user.username}")
        return True

    async def reset_password(self, user_id: str, new_password: str) -> bool:
        """Admin: reset a user's password."""
        user = await self.get_user_by_id(user_id)
        if not user:
            raise NotFoundError()

        user.hashed_password = hash_password(new_password)
        await self.session.commit()
        return True
