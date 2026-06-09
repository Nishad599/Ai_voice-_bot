import uuid
from typing import List
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User, UserRole
from app.auth.security import decode_token
from app.auth.service import auth_service
from app.database.session import get_db
from app.services.redis_service import redis_service

# OAuth2 scheme looking for token in the Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Decodes access token, verifies against blacklist, and returns active User."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token, "access")
        user_id_str: str = payload.get("sub")
        jti: str = payload.get("jti")
        if not user_id_str or not jti:
            raise credentials_exception
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError):
        raise credentials_exception

    # Check if token JTI is blacklisted (logged out)
    if await redis_service.is_token_blacklisted(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been blacklisted (logged out)",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await auth_service.get_user_by_id(db, user_id)
    if not user or not user.is_active:
        raise credentials_exception

    return user


class RoleRequired:
    """FastAPI dependency to enforce role-based access control (RBAC)."""

    def __init__(self, allowed_roles: List[UserRole]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource",
            )
        return current_user


# Handy dependency injection shortcuts
require_admin = RoleRequired([UserRole.ADMIN])
require_recruiter = RoleRequired([UserRole.ADMIN, UserRole.RECRUITER])
require_candidate = RoleRequired([UserRole.ADMIN, UserRole.CANDIDATE])
require_trainer = RoleRequired([UserRole.ADMIN, UserRole.TRAINER])
require_institute_manager = RoleRequired(
    [UserRole.ADMIN, UserRole.INSTITUTE_MANAGER]
)
