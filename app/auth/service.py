from datetime import datetime, timezone
import uuid
from typing import Optional, Tuple
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import RefreshToken, User, UserRole
from app.auth.schemas import UserCreate
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.services.redis_service import redis_service


class AuthService:
    """Service to encapsulate authorization operations (DB + Redis + Security)."""

    async def get_user_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        """Fetch active user by email address."""
        stmt = select(User).where(User.email == email, User.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_id(self, db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
        """Fetch user by primary key ID."""
        stmt = select(User).where(User.id == user_id, User.is_deleted == False)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def register_user(self, db: AsyncSession, schema: UserCreate) -> User:
        """Create a new user in the database."""
        existing = await self.get_user_by_email(db, schema.email)
        if existing:
            raise ValueError("Email is already registered")

        hashed_pass = hash_password(schema.password)
        new_user = User(
            name=schema.name,
            email=schema.email,
            password_hash=hashed_pass,
            role=schema.role,
        )

        db.add(new_user)
        await db.flush()  # Populates new_user.id
        await db.refresh(new_user)
        return new_user

    async def authenticate_user(
        self, db: AsyncSession, email: str, password: str
    ) -> Optional[User]:
        """Authenticate user credentials."""
        user = await self.get_user_by_email(db, email)
        if not user or not user.is_active:
            return None

        if not verify_password(password, user.password_hash):
            return None

        return user

    async def create_tokens(
        self, db: AsyncSession, user: User
    ) -> Tuple[str, str]:
        """Generate access and refresh tokens, storing refresh token details in DB."""
        user_id_str = str(user.id)
        access_token = create_access_token(user_id_str, user.role.value)
        refresh_token = create_refresh_token(user_id_str)

        # Parse refresh token expiry
        payload = decode_token(refresh_token, "refresh")
        expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)

        # Store refresh token in database
        db_refresh_token = RefreshToken(
            token=refresh_token,
            user_id=user.id,
            expires_at=expires_at.replace(tzinfo=None),  # store as naive utc in DB
        )
        db.add(db_refresh_token)

        # Cache session data in Redis
        session_data = {"user_id": user_id_str, "role": user.role.value}
        await redis_service.set_json(
            f"session:{user_id_str}", session_data, expire_seconds=1800
        )

        return access_token, refresh_token

    async def refresh_tokens(
        self, db: AsyncSession, refresh_token: str
    ) -> Tuple[str, str]:
        """Validate refresh token and issue new access & refresh token pair."""
        try:
            payload = decode_token(refresh_token, "refresh")
            user_id_str = payload.get("sub")
            if not user_id_str:
                raise ValueError("Invalid refresh token payload")
        except JWTError as e:
            raise ValueError(f"Invalid refresh token: {e}")

        # Check token validity in database
        stmt = select(RefreshToken).where(
            RefreshToken.token == refresh_token,
            RefreshToken.is_revoked == False,
        )
        result = await db.execute(stmt)
        db_token = result.scalar_one_or_none()

        if not db_token or db_token.expires_at < datetime.utcnow():
            raise ValueError("Refresh token expired or revoked")

        # Fetch user
        user = await self.get_user_by_id(db, db_token.user_id)
        if not user or not user.is_active:
            raise ValueError("User not active or not found")

        # Revoke old refresh token
        db_token.is_revoked = True
        await db.flush()

        # Generate new pair
        return await self.create_tokens(db, user)

    async def logout_user(self, db: AsyncSession, refresh_token: str, access_token_jti: str, access_expires_in: int) -> None:
        """Revoke refresh token in database and blacklist access token JTI in Redis."""
        # Revoke refresh token
        stmt = select(RefreshToken).where(RefreshToken.token == refresh_token)
        result = await db.execute(stmt)
        db_token = result.scalar_one_or_none()
        if db_token:
            db_token.is_revoked = True

        # Blacklist access token in Redis
        await redis_service.blacklist_token(access_token_jti, access_expires_in)


# Create singleton instance
auth_service = AuthService()
