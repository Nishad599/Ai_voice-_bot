import uuid
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User, UserRole
from app.users.schemas import UserUpdate
from app.auth.security import hash_password

class UserService:
    """Service to handle user CRUD operations."""

    async def get_user_by_id(self, db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
        """Fetch user by primary key ID."""
        stmt = select(User).where(User.id == user_id, User.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_users(
        self, db: AsyncSession, role: Optional[UserRole] = None, skip: int = 0, limit: int = 100
    ) -> List[User]:
        """List active users, optionally filtered by role."""
        stmt = select(User).where(User.is_deleted == False)
        if role:
            stmt = stmt.where(User.role == role)
        stmt = stmt.offset(skip).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def update_user(
        self, db: AsyncSession, user_id: uuid.UUID, schema: UserUpdate
    ) -> Optional[User]:
        """Update a user's details."""
        user = await self.get_user_by_id(db, user_id)
        if not user:
            return None

        update_data = schema.model_dump(exclude_unset=True)
        if "password" in update_data and update_data["password"]:
            user.password_hash = hash_password(update_data.pop("password"))

        for key, value in update_data.items():
            setattr(user, key, value)

        await db.flush()
        return user

    async def delete_user(self, db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Soft delete a user."""
        user = await self.get_user_by_id(db, user_id)
        if not user:
            return False
        user.is_deleted = True
        await db.flush()
        return True

user_service = UserService()
